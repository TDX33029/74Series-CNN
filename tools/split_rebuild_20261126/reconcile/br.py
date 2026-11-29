#!/usr/bin/env python3
"""锁定 74CNN-BRD-Bak 窗口的 EDA 调用层。

为什么需要这一层：
  - 桥上可能同时连着用户的其它项目窗口（BM1746N1）。裸调 /execute 会打到
    "active" 窗口上，可能改错项目。这里每次都按项目名反查窗口 id，显式指定。
  - 桥进程会被 CLI/长连接压死。这里统一做健康检查、自动重启、重试。

对外：
  ex(code)            -> result
  ex_raw(code)        -> 完整响应
  health()            -> dict
  ensure()            -> 确保桥在 + 我们的窗口连着
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request

PROJ_NAME = os.environ.get("EDA_PROJ_NAME", "B04A_CONV1")
PROJ_UUID = os.environ.get("EDA_PROJ_UUID", "4f132f4e6f284d97aeb591341d8f9493")
SKILL = os.environ.get("EDA_SKILL_DIR", r"C:\Users\Lenovo\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills\easyeda-api")
PORTS = list(range(49620, 49630))


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def _port():
    for p in PORTS:
        try:
            r = urllib.request.urlopen("http://127.0.0.1:%d/health" % p, timeout=2)
            d = json.load(r)
            if d.get("service") == "easyeda-bridge":
                return p
        except Exception:
            continue
    return None


def start_bridge():
    p = _port()
    if p:
        return p
    log("  桥未运行，启动中…")
    env = dict(os.environ)
    logf = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "..", ".work", "auth", "bridge.log"), "a",
                encoding="utf-8")
    subprocess.Popen(["node", os.path.join(SKILL, "scripts", "bridge-server.mjs")],
                     stdout=logf, stderr=logf, env=env,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(20):
        time.sleep(1)
        p = _port()
        if p:
            return p
    return None


def health():
    p = _port()
    if not p:
        return {}
    try:
        return json.load(urllib.request.urlopen(
            "http://127.0.0.1:%d/health" % p, timeout=3))
    except Exception:
        return {}


def windows():
    p = _port()
    if not p:
        return []
    try:
        d = json.load(urllib.request.urlopen(
            "http://127.0.0.1:%d/eda-windows" % p, timeout=5))
        return d.get("windows") or []
    except Exception:
        return []


def connector_windows():
    """从 connector 的 /health 取实时窗口（桥的 /eda-windows 会过期，K22）。"""
    for port in range(60832, 60842):
        try:
            d = json.load(urllib.request.urlopen(
                "http://127.0.0.1:%d/health" % port, timeout=3))
            ws = (((d.get("found") or {}).get("raw") or {}).get("windows")) or []
            if ws:
                return ws
        except Exception:
            continue
    return []


def find_window(want=PROJ_UUID):
    """按项目 uuid 找窗口 id。用原始调用，避免走 ex() 造成递归。"""
    p = _port() or start_bridge()
    if not p:
        return None
    cands = list(connector_windows())
    ov = os.environ.get("EDA_WINDOW_ID")
    if ov:
        cands = [{"windowId": ov}] + cands
    cands += windows()
    seen = set()
    for w in cands:
        wid = w.get("windowId")
        if not wid or wid in seen:
            continue
        seen.add(wid)
        # connector 的 context 已经给了项目 uuid，先用它做快速过滤
        ctx = w.get("context") or {}
        if ctx.get("projectUuid") and ctx.get("projectUuid") != want:
            continue
        wid = w.get("windowId")
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:%d/execute" % p,
                data=json.dumps({
                    "code": "var p=await eda.dmt_Project.getCurrentProjectInfo();"
                            "return p&&p.uuid;",
                    "windowId": wid}).encode("utf-8"),
                headers={"Content-Type": "application/json"})
            d = json.load(urllib.request.urlopen(req, timeout=20))
            if d.get("success") and d.get("result") == want:
                return wid
        except Exception:
            continue
    return None


def ex_raw(code, win=None, timeout=180):
    p = _port() or start_bridge()
    if not p:
        raise RuntimeError("bridge unavailable")
    body = {"code": code}
    if win:
        body["windowId"] = win
    req = urllib.request.Request(
        "http://127.0.0.1:%d/execute" % p,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


_WIN = None


def win_id(refresh=False):
    global _WIN
    if _WIN and not refresh:
        return _WIN
    _WIN = find_window()
    return _WIN


def ex(code, attempts=2, timeout=180):
    """在 74CNN-BRD-Bak 窗口执行。绝不落到其它项目窗口。"""
    last = None
    for a in range(attempts):
        w = win_id(refresh=(a > 0))
        if not w:
            last = "window not found for %s" % PROJ_NAME
            time.sleep(2)
            continue
        try:
            d = ex_raw(code, w, timeout)
        except Exception as e:
            last = str(e)
            time.sleep(2)
            continue
        if d.get("success"):
            return d.get("result")
        last = d.get("error") or d
        time.sleep(1)
    raise RuntimeError("EDA call failed: %s" % str(last)[:400])


if __name__ == "__main__":
    log("port    = %s" % _port())
    log("health  = %s" % health())
    log("windows = %s" % [(w.get("windowId"), w.get("active")) for w in windows()])
    w = win_id(refresh=True)
    log("ours    = %s" % w)
    if w:
        log("proj    = %s" % ex("var p=await eda.dmt_Project.getCurrentProjectInfo(); "
                                "return p&&(p.friendlyName||p.name);"))
        log("boards  = %s" % len(ex("return await eda.dmt_Board.getAllBoardsInfo();") or []))
