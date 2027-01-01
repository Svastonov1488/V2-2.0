from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import unquote

from config import SOURCES_FILE, OUTPUT_FILE
from parser.fetcher import fetch_source
from parser.extractor import process_source
from parser.validator import validate_config
from parser.country import rename_configs
from parser.checker import check_config


PROFILE_TITLE = "V2Ключи 2.0"
SUPPORT_URL = "t.me/KFCElmir"
UPDATE_INTERVAL = 1
EXPIRE = 2524608000
PING_TIMEOUT = 5

EXCLUSIONS_FILE = Path(__file__).parent / "blocked_once.txt"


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


def load_exclusions():
    if not EXCLUSIONS_FILE.exists():
        return set()

    excluded = set()
    with open(EXCLUSIONS_FILE, "r", encoding="utf-8") as file:
        for line in file:
            value = line.strip()
            if value.startswith("#") and value[1:].isdigit():
                excluded.add(int(value[1:]))
    return excluded


def main():
    print("Starting V2 Keys Parser...")

    sources = load_sources()
    configs = []

    print(f"Sources loaded: {len(sources)}")

    for source in sources:
        try:
            print(f"Processing source: {source}")
            content = fetch_source(source)

            if not content:
                print("[WARNING] Empty source")
                continue

            extracted = process_source(content)
            valid = [config for config in extracted if validate_config(config)]
            configs.extend(valid)

            print(f"Extracted: {len(extracted)}")
            print(f"Valid: {len(valid)}")

        except Exception as error:
            print(f"[ERROR] Source error: {error}")

    print(f"All valid configs, including duplicates: {len(configs)}")

    # Preserve the previous subscription if every source failed or was empty.
    if not configs:
        print("[ERROR] No configs extracted. Existing subscription was preserved.")
        return

    print("Assigning country labels and global numbers...")
    numbered_configs = rename_configs(configs)

    excluded_numbers = load_exclusions()
    output_configs = []
    excluded_count = 0

    for config in numbered_configs:
        name = unquote(config.split("#", 1)[1]) if "#" in config else ""
        number_text = name.rsplit("#", 1)[-1]
        number = int(number_text) if number_text.isdigit() else None

        if number in excluded_numbers:
            excluded_count += 1
            continue

        output_configs.append(config)

    # The regular subscription always contains no more than 30 configs.
    output_configs = output_configs[:30]

    # Exclusions are deliberately one-shot: consume them after this run.
    if EXCLUSIONS_FILE.exists():
        EXCLUSIONS_FILE.write_text("", encoding="utf-8")

    # Ping is used only to choose the AUTO shortcut. It never removes a config.
    ping_results = []
    for index, config in enumerate(output_configs, start=1):
        name = unquote(config.split("#", 1)[1]) if "#" in config else f"Config {index}"
        print(f"[PING] Checking {name} for AUTO...")
        try:
            ping_ms = check_config(config, timeout=PING_TIMEOUT)
        except Exception as error:
            print(f"[PING] Check error for {name}: {error}")
            ping_ms = None

        ping_results.append((config, ping_ms))
        print(f"[PING] {name}: {ping_ms if ping_ms is not None else 'n/a'}")

    successful_pings = [
        (config, ping_ms)
        for config, ping_ms in ping_results
        if ping_ms is not None
    ]

    auto_line = None
    best_ping = None
    if successful_pings:
        best_config, best_ping = min(successful_pings, key=lambda item: item[1])
        clean_config = best_config.split("#", 1)[0]
        auto_line = f"{clean_config}#🇪🇺 ⚡ Автовыбор"
        print(f"[AUTO] Selected config with {best_ping} ms")
    else:
        print("[AUTO] No successful ping checks; no AUTO shortcut was generated.")

    output_dir = Path(OUTPUT_FILE).parent
    output_dir.mkdir(parents=True, exist_ok=True)

    current_time = datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")

    header = [
        f"#subscription-userinfo: upload=0; download=0; total=0; expire={EXPIRE}",
        f"#profile-title: {PROFILE_TITLE}",
        f"#profile-update-interval: {UPDATE_INTERVAL}",
        f"#support-url: {SUPPORT_URL}",
        "#subscription-autoconnect: 1",
        "#subscription-autoconnect-type: lowestdelay",
        "#subscription-ping-onopen-enabled: 1",
        "#ping-type: proxy",
        "#check-url-via-proxy: https://cp.cloudflare.com/generate_204",
        (
            f"#announce: Не работает? Обновите подписку "
            f"// Автор @KFCElmir // обновлено: {current_time}"
        ),
    ]

    result_lines = list(header)

    # Migration notices appear before configs in the legacy public subscription.
    # The personal subscription Worker removes these entries by their reserved host.
    notice_configs = [
        "vless://00000000-0000-0000-0000-000000000000@notice.v2keys.invalid:443?encryption=none&type=tcp#📅 До 08.01.2027",
        "vless://00000000-0000-0000-0000-000000000000@notice.v2keys.invalid:443?encryption=none&type=tcp#⚠️ С 08.01.2027 старая подписка перестанет работать",
        "vless://00000000-0000-0000-0000-000000000000@notice.v2keys.invalid:443?encryption=none&type=tcp#Причина: переход на персональные подписки",
        "vless://00000000-0000-0000-0000-000000000000@notice.v2keys.invalid:443?encryption=none&type=tcp#📲 Новая подписка — @v2keybot",
    ]
    result_lines.extend(notice_configs)
    if auto_line:
        result_lines.append(auto_line)
    result_lines.extend(output_configs)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write("\n".join(result_lines) + "\n")

    ping_by_config = {config: ping_ms for config, ping_ms in ping_results}
    stats = {
        "servers": [
            {
                "name": unquote(item.split("#", 1)[1]) if "#" in item else "Сервер",
                "ping_ms": ping_by_config.get(item),
            }
            for item in output_configs
        ],
        "checked": len(ping_results),
        "working": len(successful_pings),
        "not_working": len(ping_results) - len(successful_pings),
        "selected": len(output_configs),
        "auto_select": auto_line is not None,
        "auto_name": "🇪🇺 ⚡ Автовыбор" if auto_line else None,
        "auto_ping_ms": best_ping,
        "parsed": len(configs),
        "excluded_once": excluded_count,
        "updated_at": current_time,
    }

    stats_path = Path(OUTPUT_FILE).parent / "status.json"
    with open(stats_path, "w", encoding="utf-8") as file:
        json.dump(stats, file, ensure_ascii=False, indent=2)

    print("--------------------------------")
    print(f"Parsed: {stats['parsed']}")
    print(f"Ping checked for AUTO: {stats['checked']}")
    print(f"Successful ping checks: {stats['working']}")
    print(f"Included regular configs: {stats['selected']}")
    print(f"Excluded for this update: {stats['excluded_once']}")
    print(f"AUTO available: {stats['auto_select']}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
