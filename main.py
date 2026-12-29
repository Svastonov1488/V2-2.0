from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from config import SOURCES_FILE, OUTPUT_FILE
from parser.fetcher import fetch_source
from parser.extractor import process_source
from parser.validator import validate_config
from parser.checker import check_config
from parser.country import rename_configs


PROFILE_TITLE = "V2Ключи 2.0"
SUPPORT_URL = "t.me/KFCElmir"
UPDATE_INTERVAL = 1
EXPIRE = 2524608000

MAX_CONFIGS = 30
MAX_WORKERS = 20


def load_sources():
    if not SOURCES_FILE.exists():
        print("[ERROR] Sources file not found")
        return []

    with open(SOURCES_FILE, "r", encoding="utf-8") as file:
        return [
            line.strip()
            for line in file
            if line.strip() and not line.strip().startswith("#")
        ]


def main():
    print("Starting V2 Keys Parser...")

    sources = load_sources()
    configs = set()

    print(f"Sources loaded: {len(sources)}")

    for source in sources:
        try:
            print(f"Processing source: {source}")

            content = fetch_source(source)

            if not content:
                print("[WARNING] Empty source")
                continue

            extracted = process_source(content)

            valid = {
                config for config in extracted
                if validate_config(config)
            }

            configs.update(valid)

            print(f"Extracted: {len(extracted)}")
            print(f"Valid: {len(valid)}")

        except Exception as error:
            print(f"[ERROR] Source error: {error}")

    print(f"Unique configs: {len(configs)}")

    # Не затираем последнюю рабочую подписку, если источник временно
    # недоступен или вернул страницу ошибки вместо конфигураций.
    if not configs:
        print("[ERROR] No configs extracted. Existing subscription was preserved.")
        return

    print("Checking authorized servers...")

    working = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        tasks = {
            executor.submit(check_config, config): config
            for config in configs
        }

        for task in as_completed(tasks):
            config = tasks[task]

            try:
                ping = task.result()

                if ping is not None:
                    working.append((ping, config))
                    print(f"[OK] {ping} ms")

            except Exception as error:
                print(f"[ERROR] Check failed: {error}")

    working.sort(key=lambda item: item[0])

    # XHTTP оставляем даже без подтверждённого пинга: если sing-box
    # не смог проверить такой транспорт, это ещё не доказывает, что он нерабочий.
    xhttp_configs = []
    for config in configs:
        try:
            parsed = urlsplit(config)
            transport = parse_qs(parsed.query).get("type", [""])[0].lower()
            if transport in {"xhttp", "splithttp"}:
                xhttp_configs.append(config)
        except ValueError:
            continue

    if not working and not xhttp_configs:
        print("[ERROR] No verified configs or XHTTP entries. Existing subscription was preserved.")
        return

    ping_by_config = {config: ping for ping, config in working}
    selected_configs = list(dict.fromkeys(xhttp_configs))[:MAX_CONFIGS]

    # После XHTTP заполняем оставшиеся места конфигами с успешной проверкой.
    for ping, config in working:
        if len(selected_configs) >= MAX_CONFIGS:
            break
        if config not in selected_configs:
            selected_configs.append(config)

    selected = [
        (ping_by_config.get(config), config)
        for config in selected_configs
    ]
    configs = selected_configs

    print("Detecting server countries...")
    configs = rename_configs(configs)

    # Отдельная запись ведёт на конфиг с минимальной TCP-задержкой,
    # измеренной GitHub Actions во время текущего обновления.
    output_configs = []
    verified_selected = [
        (ping, config) for ping, config in selected if ping is not None
    ]
    # Если проверенные по задержке конфиги есть — берём самый быстрый.
    # Если проверка не поддержала транспорт (например, XHTTP), всё равно
    # добавляем AUTO на первый доступный конфиг, а клиент использует lowestdelay.
    auto_candidate = (
        verified_selected[0][1] if verified_selected
        else (configs[0] if configs else None)
    )
    if auto_candidate:
        auto_name = quote("🇪🇺 AUTO — Автовыбор ⚡", safe="")
        output_configs.append(f"{auto_candidate.split('#', 1)[0]}#{auto_name}")

    output_configs.extend(configs)

    output_dir = Path(OUTPUT_FILE).parent
    output_dir.mkdir(parents=True, exist_ok=True)

    current_time = datetime.now(timezone.utc).strftime(
        "%d.%m.%Y %H:%M UTC"
    )

    header = [
        f"#subscription-userinfo: upload=0; download=0; total=0; expire={EXPIRE}",
        f"#profile-title: {PROFILE_TITLE}",
        f"#profile-update-interval: {UPDATE_INTERVAL}",
        f"#support-url: {SUPPORT_URL}",
        "#subscription-autoconnect: 1",
        "#subscription-autoconnect-type: lowestdelay",
        "#subscription-ping-onopen-enabled: 1",
        (
            f"#announce: Не работает? Обновите подписку "
            f"// Автор @KFCElmir // обновлено: {current_time}"
        ),
    ]

    result = "\n".join(header) + "\n"

    if output_configs:
        result += "\n".join(output_configs) + "\n"

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write(result)

    stats = {
        "checked": len(tasks),
        "working": len(working),
        "not_working": max(0, len(tasks) - len(working)),
        "selected": len(configs),
        "auto_select": bool(auto_candidate),
        "updated_at": current_time,
    }
    stats_path = Path(OUTPUT_FILE).parent / "status.json"
    with open(stats_path, "w", encoding="utf-8") as file:
        json.dump(stats, file, ensure_ascii=False, indent=2)

    print("--------------------------------")
    print(f"Checked: {stats['checked']}")
    print(f"Reachable: {stats['working']}")
    print(f"Not confirmed working: {stats['not_working']}")
    print(f"Selected: {stats['selected']}")
    print(f"Auto-select entry: {'enabled' if stats['auto_select'] else 'unavailable'}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
