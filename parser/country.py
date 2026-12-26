import hashlib
from urllib.parse import quote


# Декоративные метки стран. Они не показывают реальное расположение серверов.
COUNTRIES = [
    ("🇺🇸", "USA"),
    ("🇷🇺", "Russia"),
    ("🇩🇪", "Germany"),
    ("🇳🇱", "Netherlands"),
    ("🇫🇷", "France"),
    ("🇬🇧", "UK"),
    ("🇨🇦", "Canada"),
    ("🇯🇵", "Japan"),
    ("🇸🇬", "Singapore"),
    ("🇫🇮", "Finland"),
    ("🇸🇪", "Sweden"),
    ("🇵🇱", "Poland"),
    ("🇹🇷", "Turkey"),
    ("🇨🇭", "Switzerland"),
    ("🇮🇹", "Italy"),
    ("🇪🇸", "Spain"),
    ("🇧🇷", "Brazil"),
    ("🇮🇳", "India"),
    ("🇰🇷", "South Korea"),
    ("🇦🇺", "Australia"),
]


def _stable_country_index(config):
    # Один и тот же конфиг получает одну и ту же метку после каждого обновления.
    digest = hashlib.sha256(config.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % len(COUNTRIES)


def rename_configs(configs):
    counters = {}
    renamed = []

    for config in sorted(configs):
        flag, country = COUNTRIES[_stable_country_index(config)]
        counters[country] = counters.get(country, 0) + 1
        name = f"{flag} {country} {counters[country]}"
        clean_config = config.split("#", 1)[0]
        renamed.append(f"{clean_config}#{quote(name, safe='')}")

    return renamed
