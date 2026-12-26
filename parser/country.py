import base64
import ipaddress
import json
import socket
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from urllib.parse import quote, urlsplit

import requests


COUNTRY_NAMES = {
    "US": ("🇺🇸", "USA"),
    "RU": ("🇷🇺", "Russia"),
    "DE": ("🇩🇪", "Germany"),
    "NL": ("🇳🇱", "Netherlands"),
    "FR": ("🇫🇷", "France"),
    "GB": ("🇬🇧", "UK"),
    "CA": ("🇨🇦", "Canada"),
    "JP": ("🇯🇵", "Japan"),
    "SG": ("🇸🇬", "Singapore"),
    "FI": ("🇫🇮", "Finland"),
    "SE": ("🇸🇪", "Sweden"),
    "PL": ("🇵🇱", "Poland"),
    "TR": ("🇹🇷", "Turkey"),
    "CH": ("🇨🇭", "Switzerland"),
    "IT": ("🇮🇹", "Italy"),
    "ES": ("🇪🇸", "Spain"),
    "BR": ("🇧🇷", "Brazil"),
    "IN": ("🇮🇳", "India"),
    "KR": ("🇰🇷", "South Korea"),
    "AU": ("🇦🇺", "Australia"),
    "AT": ("🇦🇹", "Austria"),
    "BE": ("🇧🇪", "Belgium"),
    "CZ": ("🇨🇿", "Czechia"),
    "DK": ("🇩🇰", "Denmark"),
    "EE": ("🇪🇪", "Estonia"),
    "GR": ("🇬🇷", "Greece"),
    "HK": ("🇭🇰", "Hong Kong"),
    "ID": ("🇮🇩", "Indonesia"),
    "IE": ("🇮🇪", "Ireland"),
    "IL": ("🇮🇱", "Israel"),
    "LT": ("🇱🇹", "Lithuania"),
    "LU": ("🇱🇺", "Luxembourg"),
    "LV": ("🇱🇻", "Latvia"),
    "MD": ("🇲🇩", "Moldova"),
    "NO": ("🇳🇴", "Norway"),
    "RO": ("🇷🇴", "Romania"),
    "RS": ("🇷🇸", "Serbia"),
    "TH": ("🇹🇭", "Thailand"),
    "UA": ("🇺🇦", "Ukraine"),
    "VN": ("🇻🇳", "Vietnam"),
}


def _decode_vmess(config):
    try:
        payload = config.split("://", 1)[1].split("#", 1)[0].split("?", 1)[0]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
        host = data.get("add")
        return host if isinstance(host, str) and host else None
    except (ValueError, TypeError, UnicodeError):
        return None


def _decode_ss(config):
    try:
        parsed = urlsplit(config)
        if parsed.hostname:
            return parsed.hostname

        payload = config.split("://", 1)[1].split("#", 1)[0].split("?", 1)[0]
        payload += "=" * (-len(payload) % 4)
        decoded = base64.urlsafe_b64decode(payload.encode("ascii")).decode("utf-8")
        return urlsplit("ss://" + decoded).hostname
    except (ValueError, TypeError, UnicodeError):
        return None


def get_config_host(config):
    try:
        scheme = config.split("://", 1)[0].lower()
        if scheme == "vmess":
            return _decode_vmess(config)
        if scheme == "ss":
            return _decode_ss(config)
        return urlsplit(config).hostname
    except (ValueError, TypeError):
        return None


@lru_cache(maxsize=512)
def _country_for_ip(ip):
    try:
        response = requests.get(
            f"https://ipwho.is/{ip}",
            timeout=3,
            headers={"User-Agent": "V2Keys-Parser/2.0"},
        )
        response.raise_for_status()
        data = response.json()
        if data.get("success"):
            return data.get("country_code")
    except (requests.RequestException, ValueError):
        pass
    return None


@lru_cache(maxsize=512)
def get_country_code(host):
    if not host:
        return None

    try:
        try:
            ip = str(ipaddress.ip_address(host))
        except ValueError:
            addresses = socket.getaddrinfo(
                host, None, type=socket.SOCK_STREAM
            )
            if not addresses:
                return None
            ip = str(ipaddress.ip_address(addresses[0][4][0]))

        return _country_for_ip(ip)
    except (OSError, ValueError, TypeError):
        return None


def get_country_name(config):
    host = get_config_host(config)
    code = get_country_code(host)

    if not code:
        return "🌐 Unknown"

    flag, name = COUNTRY_NAMES.get(code, ("🌐", code))
    return f"{flag} {name}"


def rename_configs(configs):
    hosts = {config: get_config_host(config) for config in configs}
    unique_hosts = sorted({host for host in hosts.values() if host})

    with ThreadPoolExecutor(max_workers=10) as executor:
        list(executor.map(get_country_code, unique_hosts))

    counters = {}
    renamed = []

    for config in configs:
        country = get_country_name(config)
        counters[country] = counters.get(country, 0) + 1
        name = f"{country} {counters[country]}"
        clean_config = config.split("#", 1)[0]
        renamed.append(f"{clean_config}#{quote(name, safe='')}")

    return renamed
