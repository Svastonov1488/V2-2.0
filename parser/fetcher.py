import time
import requests
from urllib.parse import urlsplit

from config import REQUEST_TIMEOUT, MAX_SOURCE_SIZE


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "V2Keys-Parser/2.0",
]


def fetch_source(url):
    parsed = urlsplit(url)

    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        print("[BLOCKED] Invalid URL")
        return ""

    last_error = None

    for attempt in range(1, 4):
        try:
            headers = {
                "User-Agent": USER_AGENTS[(attempt - 1) % len(USER_AGENTS)],
                "Accept": "text/plain, text/*, application/json, */*",
                "Cache-Control": "no-cache",
            }

            with requests.get(
                url,
                timeout=REQUEST_TIMEOUT,
                stream=True,
                allow_redirects=True,
                headers=headers,
            ) as response:
                if response.status_code >= 500:
                    last_error = (
                        f"HTTP {response.status_code} from source "
                        f"(attempt {attempt}/3)"
                    )
                    print(f"[WARNING] {last_error}")
                    if attempt < 3:
                        time.sleep(attempt * 2)
                        continue
                    break

                response.raise_for_status()

                content = bytearray()
                for chunk in response.iter_content(8192):
                    if not chunk:
                        continue
                    content.extend(chunk)
                    if len(content) > MAX_SOURCE_SIZE:
                        raise ValueError("Source too large")

                text = content.decode("utf-8-sig", errors="ignore").strip()
                print(
                    f"[FETCH] HTTP {response.status_code}; "
                    f"type={response.headers.get('Content-Type', 'unknown')}; "
                    f"bytes={len(content)}"
                )

                if not text:
                    print("[WARNING] Source returned an empty response")
                return text

        except (requests.RequestException, ValueError) as error:
            last_error = str(error)
            print(f"[WARNING] Fetch attempt {attempt}/3 failed: {last_error}")
            if attempt < 3:
                time.sleep(attempt * 2)

    print(f"[ERROR] Could not fetch source: {last_error}")
    return ""
