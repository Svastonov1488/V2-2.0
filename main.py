from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import quote, unquote

from config import SOURCES_FILE, OUTPUT_FILE
from parser.fetcher import fetch_source
from parser.extractor import process_source
from parser.validator import validate_config
from parser.country import rename_configs


PROFILE_TITLE = "V2Ключи 2.0"
SUPPORT_URL = "t.me/KFCElmir"
UPDATE_INTERVAL = 1
EXPIRE = 2524608000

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

    # Keep the existing subscription size limit: at most 30 configs.
    output_configs = output_configs[:30]

    # Exclusions are deliberately one-shot: consume them after this run.
    if EXCLUSIONS_FILE.exists():
        EXCLUSIONS_FILE.write_text("", encoding="utf-8")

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

    result = "\n".join(header) + "\n"
    if output_configs:
        result += "\n".join(output_configs) + "\n"

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write(result)

    stats = {
        "servers": [
            {
                "name": unquote(item.split("#", 1)[1]) if "#" in item else "Сервер",
                "ping_ms": None,
            }
            for item in output_configs
        ],
        "checked": len(configs),
        "working": len(output_configs),
        "not_working": excluded_count,
        "selected": len(output_configs),
        "auto_select": False,
        "parsed": len(configs),
        "excluded_once": excluded_count,
        "updated_at": current_time,
    }

    stats_path = Path(OUTPUT_FILE).parent / "status.json"
    with open(stats_path, "w", encoding="utf-8") as file:
        json.dump(stats, file, ensure_ascii=False, indent=2)

    print("--------------------------------")
    print(f"Parsed: {stats['parsed']}")
    print(f"Excluded for this update: {stats['excluded_once']}")
    print(f"Included in subscription: {stats['selected']}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
