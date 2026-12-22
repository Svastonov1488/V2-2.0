from pathlib import Path

BASE_DIR = Path(__file__).parent

SOURCES_FILE = BASE_DIR / "sources" / "sources.txt"
OUTPUT_FILE = BASE_DIR / "output" / "subscription.txt"

SUPPORTED_PROTOCOLS = {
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

REQUEST_TIMEOUT = 15
MAX_SOURCE_SIZE = 20 * 1024 * 1024
