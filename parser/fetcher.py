import requests
from urllib.parse import urlsplit

from config import REQUEST_TIMEOUT, MAX_SOURCE_SIZE


def fetch_source(url):
    parsed = urlsplit(url)

    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        print("[BLOCKED] Invalid URL")
        return ""

    try:
        response = requests.get(
            url,
            timeout=REQUEST_TIMEOUT,
            stream=True,
            headers={
                "User-Agent": "V2Keys-Parser/2.0"
            }
        )

        response.raise_for_status()

        content = bytearray()

        for chunk in response.iter_content(8192):
            content.extend(chunk)

            if len(content) > MAX_SOURCE_SIZE:
                raise ValueError("Source too large")

        return content.decode(
            "utf-8",
            errors="ignore"
        )

    except (requests.RequestException, ValueError) as error:
        print(f"[ERROR] {error}")
        return ""
