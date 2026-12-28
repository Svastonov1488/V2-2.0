import base64
import json
import socket
import statistics
import time
from urllib.parse import urlsplit


TCP_ATTEMPTS = 3
TCP_REQUIRED_SUCCESSES = 2
TCP_TIMEOUT = 2.5
UDP_ONLY_SCHEMES = {"hysteria2", "hy2"}


def get_endpoint(config):
    try:
        scheme, value = config.split("://", 1)
        scheme = scheme.lower()

        # Hysteria2 uses QUIC over UDP. A TCP connect test cannot verify it.
        if scheme in UDP_ONLY_SCHEMES:
            return None

        if scheme == "vmess":
            token = value.split("#", 1)[0].split("?", 1)[0]
            token += "=" * (-len(token) % 4)
            data = json.loads(base64.b64decode(
                token, altchars=b"-_", validate=True
            ))
            host, port = data.get("add"), int(data.get("port"))
        elif scheme == "ss":
            parsed = urlsplit(config)
            if parsed.hostname and parsed.port:
                host, port = parsed.hostname, parsed.port
            else:
                token = value.split("#", 1)[0].split("?", 1)[0]
                token += "=" * (-len(token) % 4)
                decoded = base64.b64decode(
                    token, altchars=b"-_", validate=True
                ).decode("utf-8")
                parsed = urlsplit("ss://" + decoded)
                host, port = parsed.hostname, parsed.port
        else:
            parsed = urlsplit(config)
            host, port = parsed.hostname, parsed.port

        if not host or not port or not 1 <= int(port) <= 65535:
            return None
        return host, int(port)

    except (ValueError, TypeError, UnicodeDecodeError,
            json.JSONDecodeError, OSError):
        return None


def check_config(config, timeout=TCP_TIMEOUT):
    endpoint = get_endpoint(config)
    if not endpoint:
        return None

    host, port = endpoint
    successful_times = []

    for _ in range(TCP_ATTEMPTS):
        started = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                elapsed = (time.perf_counter() - started) * 1000
                successful_times.append(elapsed)
        except (OSError, ValueError):
            continue

    if len(successful_times) < TCP_REQUIRED_SUCCESSES:
        return None

    # Median is less affected by one unusually fast/slow network sample.
    return round(statistics.median(successful_times), 2)
