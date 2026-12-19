import re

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
        configs.add(match.rstrip(",;)]"))

    return configs


def process_source(text):
    configs = extract_configs(text)

    if not configs:
        decoded = decode_base64(text)

        if decoded:
            configs.update(extract_configs(decoded))

    return configs
