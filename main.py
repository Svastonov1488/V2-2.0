import base64
from datetime import datetime, timezone
from pathlib import Path

from config import SOURCES_FILE, OUTPUT_FILE
from parser.fetcher import fetch_source
from parser.extractor import process_source
from parser.validator import validate_config


PROFILE_TITLE = "V2Ключи 2.0"
SUPPORT_URL = "t.me/KFCElmir"
UPDATE_INTERVAL = 1
EXPIRE = 2524608000


def load_sources():
    if not SOURCES_FILE.exists():
        print("[ERROR] Sources file not found")
        return []

    sources = []

    with open(SOURCES_FILE, "r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if line and not line.startswith("#"):
                sources.append(line)

    return sources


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

            valid_count = 0
            invalid_count = 0

            for config in extracted:
                if validate_config(config):
                    configs.add(config)
                    valid_count += 1
                else:
                    invalid_count += 1

            print(f"Extracted: {len(extracted)}")
            print(f"Valid: {valid_count}")
            print(f"Rejected: {invalid_count}")

        except Exception as error:
            print(f"[ERROR] Source error: {error}")

    configs = sorted(configs)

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

    config_text = "\n".join(configs)

    encoded_configs = base64.b64encode(
        config_text.encode("utf-8")
    ).decode("ascii")

    result = "\n".join(header) + "\n"

    if configs:
        result += encoded_configs + "\n"

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write(result)

    print(f"Finished! Configurations: {len(configs)}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
