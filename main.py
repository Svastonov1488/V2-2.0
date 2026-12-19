import base64

from config import SOURCES_FILE, OUTPUT_FILE

from parser.fetcher import fetch_source
from parser.extractor import process_source
from parser.validator import validate_config


def load_sources():
    if not SOURCES_FILE.exists():
        return []

    return [
        line.strip()
        for line in SOURCES_FILE.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
        and not line.strip().startswith("#")
    ]


def main():
    print("=== V2 KEYS PARSER ===")

    sources = load_sources()
    configs = set()

    print(f"Sources: {len(sources)}")

    for url in sources:
        print(f"[FETCH] {url}")

        content = fetch_source(url)

        if content:
            configs.update(
                process_source(content)
            )

    valid = sorted(
        config
        for config in configs
        if validate_config(config)
    )

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    subscription = base64.b64encode(
        "\n".join(valid).encode("utf-8")
    ).decode("ascii")

    OUTPUT_FILE.write_text(
        subscription,
        encoding="utf-8"
    )

    print("----------------------")
    print(f"Found: {len(configs)}")
    print(f"Valid: {len(valid)}")
    print("Subscription saved!")
    print("======================")


if __name__ == "__main__":
    main()
