import base64
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.parse import parse_qs, unquote, urlsplit


SING_BOX = os.environ.get("SING_BOX_BIN", "sing-box")
# Keep the parser probe identical to the URL configured for Happ's Via Proxy GET ping.
PROBE_URL = "https://cp.cloudflare.com/generate_204"
PROBE_TIMEOUT = 8


def _decode_vmess(value):
    token = value.split("#", 1)[0].split("?", 1)[0]
    token += "=" * (-len(token) % 4)
    return json.loads(base64.b64decode(token, altchars=b"-_", validate=True))


def _tls_options(query, default_enabled=False):
    security = query.get("security", [""])[0].lower()
    enabled = default_enabled or security in {"tls", "reality"}
    if not enabled:
        return None

    tls = {"enabled": True}
    server_name = query.get("sni", query.get("peer", [""]))[0]
    if server_name:
        tls["server_name"] = server_name

    fingerprint = query.get("fp", [""])[0]
    if fingerprint:
        tls["utls"] = {"enabled": True, "fingerprint": fingerprint}

    if security == "reality":
        public_key = query.get("pbk", [""])[0]
        short_id = query.get("sid", [""])[0]
        if not public_key:
            raise ValueError("REALITY link has no public key")
        reality = {"enabled": True, "public_key": public_key}
        if short_id:
            reality["short_id"] = short_id
        tls["reality"] = reality

    return tls


def _transport(query, network):
    network = (network or "tcp").lower()
    if network in {"tcp", "raw"}:
        return None
    if network == "ws":
        result = {"type": "ws"}
        path = query.get("path", [""])[0]
        host = query.get("host", [""])[0]
        if path:
            result["path"] = path
        if host:
            result["headers"] = {"Host": host}
        return result
    if network == "grpc":
        result = {"type": "grpc"}
        service = query.get("serviceName", query.get("service_name", [""]))[0]
        if service:
            result["service_name"] = service
        return result
    if network in {"xhttp", "splithttp", "http"}:
        result = {"type": "http"}
        path = query.get("path", [""])[0]
        host = query.get("host", [""])[0]
        if path:
            result["path"] = path
        if host:
            result["host"] = [host]
        return result
    if network == "httpupgrade":
        result = {"type": "httpupgrade"}
        path = query.get("path", [""])[0]
        host = query.get("host", [""])[0]
        if path:
            result["path"] = path
        if host:
            result["host"] = host
        return result
    raise ValueError("Unsupported transport: " + network)


def _outbound_from_link(config):
    scheme, value = config.split("://", 1)
    scheme = scheme.lower()

    if scheme == "vmess":
        data = _decode_vmess(value)
        query = {
            "security": ["tls" if str(data.get("tls", "")).lower() in {"tls", "true"} else ""],
            "sni": [data.get("sni") or data.get("host") or ""],
            "fp": [data.get("fp") or ""],
            "path": [data.get("path") or ""],
            "host": [data.get("host") or ""],
            "serviceName": [data.get("path") or ""],
        }
        outbound = {
            "type": "vmess",
            "tag": "proxy",
            "server": data["add"],
            "server_port": int(data["port"]),
            "uuid": data["id"],
            "security": data.get("scy") or "auto",
            "alter_id": int(data.get("aid") or 0),
        }
        tls = _tls_options(query)
        if tls:
            outbound["tls"] = tls
        transport = _transport(query, data.get("net") or "tcp")
        if transport:
            outbound["transport"] = transport
        return outbound

    parsed = urlsplit(config)
    query = parse_qs(parsed.query, keep_blank_values=True)
    host, port = parsed.hostname, parsed.port
    if not host or not port:
        raise ValueError("Missing server address")

    if scheme == "vless":
        outbound = {
            "type": "vless",
            "tag": "proxy",
            "server": host,
            "server_port": port,
            "uuid": unquote(parsed.username or ""),
        }
        flow = query.get("flow", [""])[0]
        if flow:
            outbound["flow"] = flow
        tls = _tls_options(query)
        if tls:
            outbound["tls"] = tls
        transport = _transport(query, query.get("type", ["tcp"])[0])
        if transport:
            outbound["transport"] = transport
        return outbound

    if scheme == "trojan":
        outbound = {
            "type": "trojan",
            "tag": "proxy",
            "server": host,
            "server_port": port,
            "password": unquote(parsed.username or ""),
        }
        tls = _tls_options(query, default_enabled=True)
        if tls:
            outbound["tls"] = tls
        transport = _transport(query, query.get("type", ["tcp"])[0])
        if transport:
            outbound["transport"] = transport
        return outbound

    if scheme in {"hysteria2", "hy2"}:
        outbound = {
            "type": "hysteria2",
            "tag": "proxy",
            "server": host,
            "server_port": port,
            "password": unquote(parsed.username or ""),
            "tls": _tls_options(query, default_enabled=True),
        }
        obfs = query.get("obfs", [""])[0]
        obfs_password = query.get("obfs-password", [""])[0]
        if obfs:
            outbound["obfs"] = {"type": obfs, "password": obfs_password}
        return outbound

    if scheme == "ss":
        if parsed.username and parsed.password:
            method = unquote(parsed.username)
            password = unquote(parsed.password)
        else:
            token = value.split("@", 1)[0].split("#", 1)[0].split("?", 1)[0]
            token += "=" * (-len(token) % 4)
            decoded = base64.urlsafe_b64decode(token).decode("utf-8")
            method, password = decoded.split(":", 1)
        return {
            "type": "shadowsocks",
            "tag": "proxy",
            "server": host,
            "server_port": port,
            "method": method,
            "password": password,
        }

    if scheme in {"socks", "socks5", "socks5h"}:
        outbound = {
            "type": "socks",
            "tag": "proxy",
            "server": host,
            "server_port": port,
        }
        if parsed.username:
            outbound["username"] = unquote(parsed.username)
        if parsed.password:
            outbound["password"] = unquote(parsed.password)
        return outbound

    raise ValueError("Unsupported scheme: " + scheme)


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def check_config(config, timeout=PROBE_TIMEOUT):
    """Measure an HTTPS GET through the proxy using the same probe as Happ."""
    if not shutil.which(SING_BOX):
        print("[CHECK] sing-box executable is missing")
        return None

    process = None
    config_path = None
    try:
        outbound = _outbound_from_link(config)
        local_port = _free_port()
        sing_config = {
            "log": {"level": "error"},
            "inbounds": [{
                "type": "socks",
                "tag": "local-in",
                "listen": "127.0.0.1",
                "listen_port": local_port,
            }],
            "outbounds": [
                outbound,
                {"type": "direct", "tag": "direct"},
            ],
            "route": {"final": "proxy"},
        }

        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".json", delete=False
        ) as file:
            json.dump(sing_config, file)
            config_path = file.name

        process = subprocess.Popen(
            [SING_BOX, "run", "-c", config_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        deadline = time.monotonic() + 4
        ready = False
        while time.monotonic() < deadline:
            if process.poll() is not None:
                return None
            try:
                with socket.create_connection(("127.0.0.1", local_port), timeout=0.2):
                    ready = True
                    break
            except OSError:
                time.sleep(0.1)

        if not ready:
            return None

        result = subprocess.run(
            [
                "curl", "--silent", "--show-error",
                "--max-time", str(timeout),
                "--proxy", f"socks5h://127.0.0.1:{local_port}",
                "-o", os.devnull,
                "-w", "%{http_code} %{time_total}",
                PROBE_URL,
            ],
            capture_output=True,
            text=True,
            timeout=timeout + 2,
        )
        if result.returncode != 0:
            return None

        parts = result.stdout.strip().split()
        if len(parts) != 2 or parts[0] != "204":
            return None

        return round(float(parts[1]) * 1000, 2)

    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError,
            json.JSONDecodeError, UnicodeDecodeError):
        return None
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                process.kill()
        if config_path and os.path.exists(config_path):
            os.unlink(config_path)
