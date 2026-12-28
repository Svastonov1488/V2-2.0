import base64
import binascii
import json
import re
from urllib.parse import urlsplit

SUPPORTED = {
    "vless", "vmess", "ss", "trojan",
    "hysteria2", "hy2", "socks", "socks5", "socks5h",
}


def _valid_host(host):
    if not isinstance(host, str) or not host or len(host) > 253:
        return False
    if any(ch.isspace() for ch in host):
        return False
    return True


def _valid_port(port):
    try:
        value = int(port)
        return 1 <= value <= 65535
    except (TypeError, ValueError):
        return False


def _decode_vmess(value):
    token = value.split("#", 1)[0].split("?", 1)[0].strip()
    token += "=" * (-len(token) % 4)
    raw = base64.b64decode(token, altchars=b"-_", validate=True)
    data = json.loads(raw)
    if not isinstance(data, dict):
        return False
    host = data.get("add")
    user_id = data.get("id")
    port = data.get("port")
    return (
        _valid_host(host)
        and _valid_port(port)
        and isinstance(user_id, str)
        and bool(re.fullmatch(
            r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
            user_id
        ))
    )


def _valid_ss(config, value):
    parsed = urlsplit(config)
    if parsed.hostname and _valid_port(parsed.port):
        # SIP002 links may put credentials in userinfo or encode them.
        return bool(parsed.username or parsed.password)

    token = value.split("#", 1)[0].split("?", 1)[0]
    token += "=" * (-len(token) % 4)
    raw = base64.b64decode(token, altchars=b"-_", validate=True)
    decoded = raw.decode("utf-8")
    if "@" not in decoded:
        return False
    credentials, endpoint = decoded.rsplit("@", 1)
    host_part = urlsplit("//" + endpoint)
    return (
        ":" in credentials
        and bool(credentials.split(":", 1)[0])
        and bool(credentials.split(":", 1)[1])
        and _valid_host(host_part.hostname)
        and _valid_port(host_part.port)
    )


def validate_config(config):
    try:
        if not isinstance(config, str) or len(config) > 16384:
            return False

        scheme, value = config.split("://", 1)
        scheme = scheme.lower()

        if scheme not in SUPPORTED or not value.strip():
            return False

        if scheme == "vmess":
            return _decode_vmess(value)

        if scheme == "ss":
            return _valid_ss(config, value)

        parsed = urlsplit(config)
        if not _valid_host(parsed.hostname):
            return False
        if not _valid_port(parsed.port):
            return False

        # UUID-based VLESS links must contain a plausible user identifier.
        if scheme == "vless":
            user_id = parsed.username or ""
            if not re.fullmatch(
                r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
                user_id
            ):
                return False

        # Trojan requires a non-empty password before the @ separator.
        if scheme == "trojan" and not parsed.username:
            return False

        return True

    except (ValueError, TypeError, UnicodeDecodeError,
            binascii.Error, json.JSONDecodeError):
        return False
