import ipaddress
import socket
from collections import defaultdict
from urllib.parse import quote, urlsplit

import requests


GEOIP_URL = "http://ip-api.com/batch"
GEOIP_TIMEOUT = 12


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


def _flag(country_code):
    if not country_code or len(country_code) != 2 or not country_code.isalpha():
        return "🌐"
    return "".join(chr( ord(char.upper()) + 127397) for char in country_code)


def _lookup_countries(ips):
    """Look up public server IPs only; never send proxy credentials or UUIDs."""
    if not ips:
        return {}

    payload = [
        {"query": ip, "fields": "status,country,countryCode"}
        for ip in sorted(ips)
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
        return {}

    result = {}
    for ip, item in zip(sorted(ips), data):
        if item.get("status") == "success":
            result[ip] = (
                _flag(item.get("countryCode")),
                item.get("country") or "Unknown",
            )
    return result


def rename_configs(configs):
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
    counters = defaultdict(int)
    renamed = []

    for config in sorted(configs):
        ip = hosts.get(config)
        flag, country = countries.get(ip, ("🌐", "Unknown"))
        counters[country] += 1
        name = f"{flag} {country} {counters[country]}"
        clean_config = config.split("#", 1)[0]
        renamed.append(f"{clean_config}#{quote(name, safe='')}")

    return renamed
