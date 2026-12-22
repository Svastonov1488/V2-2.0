import re
import json

from config import SUPPORTED_PROTOCOLS
from parser.decoder import decode_base64


def extract_configs(text):
    configs = set()

    protocols = "|".join(
        re.escape(protocol)
        for protocol in SUPPORTED_PROTOCOLS
    )

    pattern = re.compile(
        rf"(?:{protocols})://[^\s<>\"']+",
        re.IGNORECASE
    )

    for match in pattern.findall(text):
        configs.add(match.rstrip(",;)]}\""))

    return configs


def extract_from_json(data):
    configs = set()

    if isinstance(data, dict):
        for value in data.values():
            configs.update(extract_from_json(value))

    elif isinstance(data, list):
        for item in data:
            configs.update(extract_from_json(item))

    elif isinstance(data, str):
        configs.update(extract_configs(data))

        decoded = decode_base64(data)
        if decoded:
            configs.update(extract_configs(decoded))

            try:
                parsed = json.loads(decoded)
                configs.update(extract_from_json(parsed))
            except (json.JSONDecodeError, TypeError):
                pass

    return configs


def process_source(text):
    configs = set()

    if not isinstance(text, str) or not text.strip():
        return configs

    configs.update(extract_configs(text))

    try:
        json_data = json.loads(text)
        configs.update(extract_from_json(json_data))
    except (json.JSONDecodeError, TypeError):
        pass

    decoded = decode_base64(text)

    if decoded:
        configs.update(extract_configs(decoded))

        try:
            json_data = json.loads(decoded)
            configs.update(extract_from_json(json_data))
        except (json.JSONDecodeError, TypeError):
            pass

    return configs
