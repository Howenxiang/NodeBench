import ipaddress
import json
import os
import queue
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

HOME = Path(__file__).resolve().parent
CORE = "mihomo.exe" if os.name == "nt" else "mihomo"
sources = ("Cloudflare", "Speedtest.net", "Netflix FAST.com")
events = queue.Queue()
stop = threading.Event()
clock = time.monotonic


class Problem(Exception):
    pass


def check():
    if stop.is_set():
        raise InterruptedError


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(s, url, **kwargs):
    check()
    r = s.get(url, timeout=(5, 7), **kwargs)
    if r.status_code not in (200, 206):
        r.close()
        raise Problem(f"HTTP {r.status_code}")
    return r


def targets(s, source, limit):
    if source == sources[0]:
        return [f"https://speed.cloudflare.com/__down?bytes={min(limit, 100000000)}"]
    if source == sources[1]:
        sites = get(
            s,
            "https://www.speedtest.net/api/js/servers?engine=js&https_functional=true&limit=5",
        ).json()
        return [
            "https://" + x["host"] + "/download?size=25000000"
            for x in sites[:5]
            if x.get("host")
        ]
    page = get(s, "https://fast.com/").text
    script = re.search(r'src="(/(?:app|fast)-[\w.-]+\.js)"', page)
    if not script:
        raise Problem("FAST 页面已变化")
    js = get(s, "https://fast.com" + script[1]).text
    token = re.search(r'token\s*:\s*"([\w=+/.-]+)"', js)
    if not token:
        raise Problem("FAST 参数解析失败")
    data = get(
        s,
        "https://api.fast.com/netflix/speedtest/v2",
        params=dict(https="true", token=token[1], urlCount=5),
    ).json()
    return [
        x["url"].replace("/speedtest?", "/speedtest/range/0-25000000?")
        for x in data["targets"]
        if x["url"].startswith("https://")
        and (urlsplit(x["url"]).hostname or "").endswith(".nflxvideo.net")
    ]


def reason(e):
    if isinstance(e, Problem):
        return str(e)
    if isinstance(e, requests.Timeout):
        return "连接或读取超时"
    if isinstance(e, requests.exceptions.SSLError):
        return "TLS 握手失败"
    if isinstance(e, requests.ConnectionError):
        return "连接失败"
    return type(e).__name__


def measure(s, source, seconds, mb, name):
    limit = mb * 1048576
    error = "没有可用服务器"
    for url in targets(s, source, limit):
        total = 0
        start = last = clock()
        try:
            while total < limit and clock() - start < seconds:
                with get(s, url, stream=True, allow_redirects=False) as r:
                    kind = r.headers.get("Content-Type", "").lower()
                    if kind.startswith("text/") or "json" in kind:
                        raise Problem("测速站返回非测速内容")
                    before = total
                    while total < limit:
                        check()
                        part = r.raw.read1(min(65536, limit - total))
                        if not part:
                            break
                        if not total:
                            first = clock() - start
                        total += len(part)
                        elapsed = clock() - start
                        if clock() - last > 0.24:
                            events.put(
                                (
                                    "live",
                                    (name, total * 8 / elapsed / 1e6, total / 1048576),
                                )
                            )
                            last = clock()
                        if elapsed >= seconds:
                            break
                    if (
                        total - before < 16384
                        and total < limit
                        and clock() - start < seconds
                    ):
                        raise Problem("响应过短")
            if total:
                return (
                    round(total * 8 / elapsed / 1e6, 2),
                    round(total / 1048576 / elapsed, 2),
                    round(first * 1000),
                    round(total / 1048576, 3),
                    urlsplit(url).hostname,
                )
        except InterruptedError:
            raise
        except Exception as e:
            if total:
                raise
            error = reason(e)
    raise Problem(error)


def ping0(s):
    try:
        return query_geo(s, "https://ping0.cc/geo")
    except (requests.Timeout, requests.ConnectionError):
        check()
        return query_geo(s, "https://ipv4.ping0.cc/geo")


def query_geo(s, url):
    with get(
        s,
        url,
        headers={"User-Agent": "curl/8.10.1"},
        allow_redirects=False,
        stream=True,
    ) as resp:
        fields = (
            resp.raw.read(4096, decode_content=True).decode("utf-8-sig").splitlines()
        )
    try:
        ip = str(ipaddress.ip_address(fields[0].strip()))
    except (IndexError, ValueError):
        raise Problem("Ping0 返回格式异常")
    return (ip, *[v.strip() for v in (fields[1:4] + [""] * 3)[:3]], "")


def run(sub, source, seconds, mb, mode, chosen=None, tag=""):
    stage = "读取订阅"
    try:
        exe = str(HOME / CORE) if (HOME / CORE).exists() else shutil.which(CORE)
        if not exe:
            raise Problem("请将 Mihomo 内核放到程序目录")
        with (
            tempfile.TemporaryDirectory(prefix="nodebench-") as folder,
            requests.Session() as api,
        ):
            root = Path(folder)
            if isinstance(sub, bytes):
                raw = sub
            elif sub.startswith(("https://", "http://")):
                raw = get(api, sub, headers={"User-Agent": "mihomo/1.19.35"}).content
            else:
                raw = Path(sub).read_bytes()
            if not raw.strip() or raw.lstrip().startswith(b"<"):
                raise Problem("订阅为空或返回网页")
            (root / "nodes.txt").write_bytes(raw)
            stage = "加载 Mihomo"
            api.trust_env = False
            proxy, ctrl = port(), port()
            while ctrl == proxy:
                ctrl = port()
            secret = secrets.token_hex(24)
            group = "Bench" + secret[:8]
            cfg = {
                "mixed-port": proxy,
                "external-controller": f"127.0.0.1:{ctrl}",
                "secret": secret,
                "allow-lan": False,
                "mode": "rule",
                "log-level": "silent",
                "profile": {"store-selected": False},
                "proxy-providers": {
                    "local": {
                        "type": "file",
                        "path": "./nodes.txt",
                        "health-check": {"enable": False},
                    }
                },
                "proxy-groups": [{"name": group, "type": "select", "use": ["local"]}],
                "rules": ["MATCH," + group],
            }
            (root / "config.yaml").write_text(json.dumps(cfg), encoding="utf8")
            api.headers.update(Authorization="Bearer " + secret)
            endpoint = f"http://127.0.0.1:{ctrl}/proxies/" + group
            proc = subprocess.Popen(
                [exe, "-d", folder],
                cwd=folder,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            try:
                for _ in range(100):
                    check()
                    if proc.poll() is not None:
                        raise Problem("内核退出，请检查订阅格式和内核版本")
                    try:
                        reply = api.get(endpoint, timeout=1)
                        reply.raise_for_status()
                        names = reply.json()["all"]
                        break
                    except requests.ConnectionError:
                        time.sleep(0.1)
                else:
                    raise Problem("内核启动超时")
                names = [
                    n
                    for n in names
                    if n.upper()
                    not in (
                        "DIRECT",
                        "REJECT",
                        "COMPATIBLE",
                        "PASS",
                        "REJECT-DROP",
                        "GLOBAL",
                    )
                ]
                if not names:
                    raise Problem("没有匹配的节点，请检查筛选条件和订阅")
                if chosen is None:
                    info = get(
                        api, f"http://127.0.0.1:{ctrl}/providers/proxies/local"
                    ).json()["proxies"]
                    types = {p["name"]: p["type"] for p in info}
                    events.put(
                        ("nodes", (tag, raw, [(n, types.get(n, "—")) for n in names]))
                    )
                    return "解析完成"
                names = [n for n in names if n in chosen]
                for i, name in enumerate(names, 1):
                    check()
                    events.put(("progress", (i, len(names), (tag, name))))
                    try:
                        if proc.poll() is not None:
                            raise Problem("内核已退出")
                        api.put(
                            endpoint, json={"name": name}, timeout=3
                        ).raise_for_status()
                        if get(api, endpoint).json()["now"] != name:
                            raise Problem("节点切换失败")
                        with requests.Session() as s:
                            s.trust_env = False
                            s.proxies = dict.fromkeys(
                                ("https", "http"), f"http://127.0.0.1:{proxy}"
                            )
                            s.headers["Accept-Encoding"] = "identity"
                            if mode != "speed":
                                try:
                                    geo = ping0(s)
                                except InterruptedError:
                                    raise
                                except Exception as exc:
                                    geo = ("", "", "", "", reason(exc))
                                events.put(("geo", ((tag, name), geo)))
                                if mode == "ip":
                                    continue
                                check()
                            result = measure(s, source, seconds, mb, (tag, name))
                    except InterruptedError:
                        raise
                    except Exception as e:
                        result = ("", "", "", "", reason(e))
                    if mode == "ip":
                        events.put(("geo", ((tag, name), ("", "", "", "", result[-1]))))
                    else:
                        events.put(("row", ((tag, name), source, *result)))
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait()
        status = "测速完成"
    except InterruptedError:
        status = "已停止"
    except Exception as e:
        status = stage + " · " + reason(e)
    return "IP 检测完成" if mode == "ip" and status == "测速完成" else status
