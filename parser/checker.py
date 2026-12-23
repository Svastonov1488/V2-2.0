
import base64
import json
import socket
import time

from urllib.parse import urlsplit


def get_endpoint(config):
    try:
        scheme, value = config.split("://", 1)
        scheme = scheme.lower()

        if scheme == "vmess":
            token = value.split("#", 1)[0].split("?", 1)[0]
            padding = "=" * (-len(token) % 4)

            decoded = base64.b64decode(
                token + padding,
                altchars=b"-_"
            )

            data = json.loads(decoded)

            return data.get("add"), int(data.get("port"))

        if scheme == "ss":
            parsed = urlsplit(config)

            if parsed.hostname and parsed.port:
                return parsed.hostname, parsed.port

            token = value.split("#", 1)[0].split("?", 1)[0]
            padding = "=" * (-len(token) % 4)

            decoded = base64.b64decode(
                token + padding,
                altchars=b"-_"
            ).decode("utf-8")

            parsed = urlsplit("ss://" + decoded)

        else:
            parsed = urlsplit(config)

        if not parsed.hostname or not parsed.port:
            return None

        return parsed.hostname, parsed.port

    except (ValueError, TypeError, UnicodeDecodeError,
            json.JSONDecodeError):
        return None


def check_config(config, timeout=3):
    endpoint = get_endpoint(config)

    if not endpoint:
        return None

    host, port = endpoint

    try:
        start = time.perf_counter()

        with socket.create_connection(
            (host, port),
            timeout=timeout
        ):
            return round(
                (time.perf_counter() - start) * 1000,
                2
            )

    except (OSError, ValueError):
        return None
