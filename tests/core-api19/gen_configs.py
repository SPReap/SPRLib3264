#!/usr/bin/env python3
"""Writes test configs for Xray or sing-box.

usage: gen_configs.py <xray|singbox> <new_rules: true|false> <outdir>

c1  SOCKS -> direct                         (port 10808)
c4  same as c1 on its own port, for the default-DNS check (10848)
c2  SOCKS -> VLESS -> direct, loopback      (10818 / 10819)
c3  SOCKS -> VLESS+Reality -> direct        (10828 / 10829)  Reality dest is 1.1.1.1:443
c5  SOCKS -> direct with explicit DNS       (10838)
c6  sing-box only: opens a tun interface    (tun0)
"""
import base64, json, os, sys
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, PublicFormat, NoEncryption

fam, new_rules, out = sys.argv[1], sys.argv[2] == "true", sys.argv[3]
os.makedirs(out, exist_ok=True)

UUID = "5783a3e7-e373-51cd-8642-c83782b807c5"
SID = "0123abcd"
SNI = "one.one.one.one"


def b64u(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


key = X25519PrivateKey.generate()
PRIV = b64u(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
PUB = b64u(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))


def save(name, cfg):
    with open(os.path.join(out, name + ".json"), "w") as f:
        json.dump(cfg, f, indent=1)


if fam == "xray":
    log = {"loglevel": "debug"}
    socks = lambda port, tag="in": {"tag": tag, "listen": "127.0.0.1", "port": port,
                                    "protocol": "socks", "settings": {"auth": "noauth", "udp": False}}
    vless_in = lambda port, tag, stream=None: dict(
        {"tag": tag, "listen": "127.0.0.1", "port": port, "protocol": "vless",
         "settings": {"clients": [{"id": UUID}], "decryption": "none"}},
        **({"streamSettings": stream} if stream else {}))
    vless_out = lambda port, stream=None: dict(
        {"tag": "proxy", "protocol": "vless",
         "settings": {"vnext": [{"address": "127.0.0.1", "port": port,
                                 "users": [{"id": UUID, "encryption": "none"}]}]}},
        **({"streamSettings": stream} if stream else {}))
    direct = {"tag": "direct", "protocol": "freedom"}
    routing = {"rules": [{"type": "field", "inboundTag": ["in"], "outboundTag": "proxy"},
                         {"type": "field", "inboundTag": ["srv"], "outboundTag": "direct"}]}

    save("c1", {"log": log, "inbounds": [socks(10808)], "outbounds": [direct]})
    save("c4", {"log": log, "inbounds": [socks(10848)], "outbounds": [direct]})
    save("c2", {"log": log, "inbounds": [socks(10818), vless_in(10819, "srv")],
                "outbounds": [vless_out(10819), direct], "routing": routing})
    save("c3", {"log": log,
                "inbounds": [socks(10828), vless_in(10829, "srv", {
                    "network": "tcp", "security": "reality",
                    "realitySettings": {"dest": "1.1.1.1:443", "serverNames": [SNI],
                                        "privateKey": PRIV, "shortIds": [SID]}})],
                "outbounds": [vless_out(10829, {
                    "network": "tcp", "security": "reality",
                    "realitySettings": {"serverName": SNI, "fingerprint": "chrome",
                                        "publicKey": PUB, "shortId": SID}}), direct],
                "routing": routing})
    save("c5", {"log": log, "dns": {"servers": ["1.1.1.1", "8.8.8.8"]},
                "inbounds": [socks(10838)],
                "outbounds": [{"tag": "direct", "protocol": "freedom",
                               "settings": {"domainStrategy": "UseIP"}}]})
else:
    log = {"level": "debug"}
    socks = lambda port, tag="in": {"type": "socks", "tag": tag, "listen": "127.0.0.1", "listen_port": port}
    vless_in = lambda port, tag, tls=None: dict(
        {"type": "vless", "tag": tag, "listen": "127.0.0.1", "listen_port": port, "users": [{"uuid": UUID}]},
        **({"tls": tls} if tls else {}))
    vless_out = lambda port, tls=None: dict(
        {"type": "vless", "tag": "proxy", "server": "127.0.0.1", "server_port": port, "uuid": UUID},
        **({"tls": tls} if tls else {}))
    direct = {"type": "direct", "tag": "direct"}

    def rule(inbound, outbound):
        r = {"inbound": [inbound], "outbound": outbound}
        if new_rules:
            r = {"inbound": [inbound], "action": "route", "outbound": outbound}
        return r

    route = {"rules": [rule("in", "proxy"), rule("srv", "direct")], "final": "direct"}

    save("c1", {"log": log, "inbounds": [socks(10808)], "outbounds": [direct], "route": {"final": "direct"}})
    save("c4", {"log": log, "inbounds": [socks(10848)], "outbounds": [direct], "route": {"final": "direct"}})
    save("c2", {"log": log, "inbounds": [socks(10818), vless_in(10819, "srv")],
                "outbounds": [vless_out(10819), direct], "route": route})
    save("c3", {"log": log,
                "inbounds": [socks(10828), vless_in(10829, "srv", {
                    "enabled": True, "server_name": SNI,
                    "reality": {"enabled": True, "handshake": {"server": "1.1.1.1", "server_port": 443},
                                "private_key": PRIV, "short_id": [SID]}})],
                "outbounds": [vless_out(10829, {
                    "enabled": True, "server_name": SNI,
                    "utls": {"enabled": True, "fingerprint": "chrome"},
                    "reality": {"enabled": True, "public_key": PUB, "short_id": SID}}), direct],
                "route": route})
    if new_rules:
        c5 = {"log": log, "dns": {"servers": [{"type": "udp", "tag": "d", "server": "1.1.1.1"}]},
              "inbounds": [socks(10838)], "outbounds": [direct],
              "route": {"default_domain_resolver": "d", "final": "direct"}}
    else:
        c5 = {"log": log, "dns": {"servers": [{"tag": "d", "address": "1.1.1.1"}]},
              "inbounds": [socks(10838)], "outbounds": [direct], "route": {"final": "direct"}}
    save("c5", c5)
    save("c6", {"log": log,
                "inbounds": [{"type": "tun", "tag": "tun-in", "interface_name": "tun0",
                              "address": ["172.19.0.1/30"], "auto_route": False, "stack": "system"}],
                "outbounds": [direct], "route": {"final": "direct"}})
print("configs written to", out)
