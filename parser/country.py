import ipaddress
import socket
from urllib.parse import urlsplit

import requests


GEOIP_URL = "http://ip-api.com/batch"
GEOIP_TIMEOUT = 12

# Country names returned by ip-api.com -> Unicode flag emoji.
# Keep the readable country name too, so clients can show both.
COUNTRY_FLAGS = {
    "Russia": "🇷🇺",
    "Spain": "🇪🇸",
    "Poland": "🇵🇱",
    "Switzerland": "🇨🇭",
    "Germany": "🇩🇪",
    "France": "🇫🇷",
    "Netherlands": "🇳🇱",
    "United Kingdom": "🇬🇧",
    "United States": "🇺🇸",
    "Canada": "🇨🇦",
    "Italy": "🇮🇹",
    "Sweden": "🇸🇪",
    "Finland": "🇫🇮",
    "Norway": "🇳🇴",
    "Denmark": "🇩🇰",
    "Czechia": "🇨🇿",
    "Czech Republic": "🇨🇿",
    "Austria": "🇦🇹",
    "Belgium": "🇧🇪",
    "Romania": "🇷🇴",
    "Bulgaria": "🇧🇬",
    "Ukraine": "🇺🇦",
    "Turkey": "🇹🇷",
    "Türkiye": "🇹🇷",
    "Japan": "🇯🇵",
    "Singapore": "🇸🇬",
    "Hong Kong": "🇭🇰",
    "South Korea": "🇰🇷",
    "Australia": "🇦🇺",
    "Brazil": "🇧🇷",
    "India": "🇮🇳",
    "Latvia": "🇱🇻",
    "Lithuania": "🇱🇹",
    "Estonia": "🇪🇪",
    "Portugal": "🇵🇹",
    "Greece": "🇬🇷",
    "Ireland": "🇮🇪",
    "Luxembourg": "🇱🇺",
    "Moldova": "🇲🇩",
    "Serbia": "🇷🇸",
    "Slovakia": "🇸🇰",
    "Slovenia": "🇸🇮",
    "Hungary": "🇭🇺",
    "Iceland": "🇮🇸",
    "Israel": "🇮🇱",
    "United Arab Emirates": "🇦🇪",
}


def _public_ipv4(host):
    """Return a public IPv4 address for an IP literal or hostname."""
    try:
        address = ipaddress.ip_address(host)
        if isinstance(address, ipaddress.IPv4Address) and address.is_global:
            return str(address)
        return None
    except ValueError:
        pass

    try:
        addresses = socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)
    except (OSError, socket.gaierror):
        return None

    for item in addresses:
        candidate = item[4][0]
        try:
            address = ipaddress.ip_address(candidate)
            if isinstance(address, ipaddress.IPv4Address) and address.is_global:
                return str(address)
        except ValueError:
            continue
    return None


def _lookup_countries(ips):
    """Look up public server IPs only; never send proxy credentials or UUIDs."""
    if not ips:
        return {}

    result = {}
    sorted_ips = sorted(ips)

    # ip-api batch endpoint accepts at most 100 addresses per request.
    for start in range(0, len(sorted_ips), 100):
        chunk = sorted_ips[start:start + 100]
        payload = [
            {"query": ip, "fields": "status,country"}
            for ip in chunk
        ]
        try:
            response = requests.post(
                GEOIP_URL,
                json=payload,
                timeout=GEOIP_TIMEOUT,
                headers={"User-Agent": "V2Keys-Parser/2.0"},
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError):
            print("[WARNING] Geo-IP lookup unavailable; using Unknown labels")
            continue

        for ip, item in zip(chunk, data):
            if item.get("status") == "success":
                result[ip] = item.get("country") or "Unknown"

    return result


def rename_configs(configs):
    """Assign one global, sequential number to every config in the subscription."""
    hosts = {}
    ips = set()

    for config in configs:
        try:
            host = urlsplit(config.split("#", 1)[0]).hostname
        except ValueError:
            host = None

        if not host:
            continue

        ip = _public_ipv4(host)
        if ip:
            hosts[config] = ip
            ips.add(ip)

    countries = _lookup_countries(ips)
    renamed = []

    # Sorting makes numbering deterministic for an unchanged set of configs.
    for number, config in enumerate(sorted(configs), start=1):
        ip = hosts.get(config)
        country = countries.get(ip, "Unknown")
        flag = COUNTRY_FLAGS.get(country, "")
        clean_config = config.split("#", 1)[0]
        label = f"{flag} {country}".strip()
        renamed.append(f"{clean_config}#{label} #{number}")

    return renamed
