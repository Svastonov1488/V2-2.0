import json
import re
from urllib.parse import quote, urlencode

from config import SUPPORTED_PROTOCOLS
from parser.decoder import decode_base64


def extract_configs(text):
    configs = set()
    protocols = "|".join(re.escape(protocol) for protocol in SUPPORTED_PROTOCOLS)
    pattern = re.compile(rf"(?:{protocols})://[^\\s<>\\\"']+", re.IGNORECASE)

    for match in pattern.findall(text):
        configs.add(match.rstrip(",;)]}\\\"'"))
    return configs


def _xray_outbound_to_links(outbound):
    """Convert supported Xray JSON proxy outbounds into shareable URI links."""
    links = set()
    if not isinstance(outbound, dict):
        return links

    protocol = str(outbound.get("protocol", "")).lower()
    if protocol != "vless":
        return links

    settings = outbound.get("settings") or {}
    stream = outbound.get("streamSettings") or {}
    security = str(stream.get("security", "none")).lower()
    network = str(stream.get("network", "tcp")).lower()
    reality = stream.get("realitySettings") or {}
    tls = stream.get("tlsSettings") or {}
    sockopt = stream.get("sockopt") or {}

    vnext = settings.get("vnext") or []
    for server in vnext:
        if not isinstance(server, dict):
            continue
        address = server.get("address")
        port = server.get("port")
        users = server.get("users") or []
        if not address or not port or not users:
            continue

        user = users[0] if isinstance(users[0], dict) else {}
        user_id = user.get("id")
        if not user_id:
            continue

        params = {
            "encryption": user.get("encryption", "none"),
            "security": security,
            "type": network,
        }
        flow = user.get("flow")
        if flow:
            params["flow"] = flow

        if security == "reality":
            if reality.get("serverName"):
                params["sni"] = reality["serverName"]
            if reality.get("fingerprint"):
                params["fp"] = reality["fingerprint"]
            if reality.get("publicKey"):
                params["pbk"] = reality["publicKey"]
            if reality.get("shortId"):
                params["sid"] = reality["shortId"]
            if reality.get("spiderX"):
                params["spx"] = reality["spiderX"]
        elif security == "tls":
            if tls.get("serverName"):
                params["sni"] = tls["serverName"]
            if tls.get("fingerprint"):
                params["fp"] = tls["fingerprint"]
            if tls.get("alpn"):
                params["alpn"] = ",".join(tls["alpn"])
            if tls.get("allowInsecure"):
                params["allowInsecure"] = "1"

        if network == "ws":
            ws = stream.get("wsSettings") or {}
            if ws.get("path"):
                params["path"] = ws["path"]
            headers = ws.get("headers") or {}
            if headers.get("Host"):
                params["host"] = headers["Host"]
        elif network == "grpc":
            grpc = stream.get("grpcSettings") or {}
            if grpc.get("serviceName"):
                params["serviceName"] = grpc["serviceName"]
            if grpc.get("authority"):
                params["authority"] = grpc["authority"]
            if grpc.get("mode"):
                params["mode"] = grpc["mode"]
        elif network in {"xhttp", "splithttp"}:
            xhttp = stream.get("xhttpSettings") or stream.get("splithttpSettings") or {}
            if xhttp.get("path"):
                params["path"] = xhttp["path"]
            if xhttp.get("host"):
                params["host"] = xhttp["host"]
            if xhttp.get("mode"):
                params["mode"] = xhttp["mode"]

        if sockopt.get("domainStrategy"):
            params["domainStrategy"] = sockopt["domainStrategy"]

        try:
            port = int(port)
            if not (1 <= port <= 65535):
                continue
        except (TypeError, ValueError):
            continue

        host = str(address)
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"

        tag = str(outbound.get("tag") or "xray-node")
        fragment = quote(tag, safe="")
        query = urlencode(params, doseq=True, safe=",")
        links.add(f"vless://{quote(str(user_id), safe='')}@{host}:{port}?{query}#{fragment}")

    return links


def extract_from_json(data):
    configs = set()

    if isinstance(data, dict):
        # Xray profile: one JSON may contain many proxy outbounds and a balancer.
        configs.update(_xray_outbound_to_links(data))
        outbounds = data.get("outbounds")
        if isinstance(outbounds, list):
            for outbound in outbounds:
                configs.update(_xray_outbound_to_links(outbound))

        for value in data.values():
            configs.update(extract_from_json(value))

    elif isinstance(data, list):
        for item in data:
            configs.update(extract_from_json(item))

    elif isinstance(data, str):
        configs.update(extract_configs(data))
        decoded = decode_base64(data)
        if decoded:
            configs.update(extract_configs(decoded))
            try:
                configs.update(extract_from_json(json.loads(decoded)))
            except (json.JSONDecodeError, TypeError):
                pass

    return configs


def process_source(text):
    configs = set()
    if not isinstance(text, str) or not text.strip():
        return configs

    configs.update(extract_configs(text))
    try:
        configs.update(extract_from_json(json.loads(text)))
    except (json.JSONDecodeError, TypeError):
        pass

    decoded = decode_base64(text)
    if decoded:
        configs.update(extract_configs(decoded))
        try:
            configs.update(extract_from_json(json.loads(decoded)))
        except (json.JSONDecodeError, TypeError):
            pass

    return configs
