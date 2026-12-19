import base64
import json

from urllib.parse import urlsplit


SUPPORTED = {
    "vless",
    "vmess",
    "ss",
    "trojan",
    "hysteria2",
    "hy2",
    "socks",
    "socks5",
    "socks5h",
}


def validate_config(config):
    try:
        scheme, value = config.split("://", 1)
        scheme = scheme.lower()

        if scheme not in SUPPORTED or not value:
            return False

        if scheme == "vmess":
            padding = "=" * (-len(value) % 4)

            decoded = base64.b64decode(
                value + padding,
                altchars=b"-_",
                validate=True
            )

            data = json.loads(decoded)

            return (
                isinstance(data, dict)
                and bool(data.get("add"))
                and bool(data.get("port"))
            )

        parsed = urlsplit(config)

        if not parsed.hostname:
            return False

        if parsed.port is None:
            return False

        return 1 <= parsed.port <= 65535

    except (ValueError, TypeError, UnicodeDecodeError):
        return False

    except Exception:
        return False
