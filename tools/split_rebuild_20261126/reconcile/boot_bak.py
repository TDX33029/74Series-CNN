"""Restart EDA clean and open 74CNN-BRD-Bak; return ready window id.

用法:  python -I reconcile/boot_bak.py
输出最后一行: WINDOW=<id>  或  BOOT_FAIL
"""
from __future__ import annotations

import json
import subprocess
import sys
import time

PROJ_UUID = "55e025f4a40c4e6bbd30f7418396e7c3"
PROJ_NAME = "74CNN-BRD-Bak"
EDA_EXE = r"C:\Program Files\lceda-pro\lceda-pro.exe"
WS = r"C:\Users\Lenovo\AppData\Local\LCEDA-Pro\window-state.json"


def run(args, timeout=120):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        return json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        return None


def health():
    return run(["easyeda", "health"])


def windows():
    d = health()
    return (d or {}).get("found", {}).get("raw", {}).get("windows", [])


def fix_ws():
    try:
        d = json.load(open(WS, encoding="utf-8"))
    except Exception:
        return
    b = d.get("bounds") or {}
    if b.get("width", 0) > 3000 or b.get("height", 0) > 2000:
        d["bounds"] = {"x": 100, "y": 60, "width": 1600, "height": 950}
        d["maximized"] = False
        json.dump(d, open(WS, "w", encoding="utf-8"), indent=4)
        print("fixed window-state.json", flush=True)


def boot(kill=True):
    if kill:
        subprocess.run(["powershell", "-Command",
                        "Get-Process lceda-pro -ErrorAction SilentlyContinue | Stop-Process -Force"],
                       capture_output=True, timeout=60)
        time.sleep(5)
    fix_ws()
    subprocess.run(["powershell", "-Command", "Start-Process '%s'" % EDA_EXE],
                   capture_output=True, timeout=60)
    w = None
    for _ in range(48):
        time.sleep(5)
        ws = windows()
        for x in ws:
            if (x.get("context") or {}).get("projectName") == PROJ_NAME:
                w = x["windowId"]
                break
        if w:
            break
        if ws:
            run(["easyeda", "project", "open", "--window", ws[0]["windowId"],
                 "--project-uuid", PROJ_UUID,
                 "--allow-discard-unsaved"], timeout=180)
    if not w:
        print("BOOT_FAIL: no window", flush=True)
        return None
    print("window=%s" % w, flush=True)
    for _ in range(48):
        time.sleep(5)
        d = run(["easyeda", "board", "list", "--project", PROJ_UUID,
                 "--window", w])
        n = len(((d or {}).get("result") or {}).get("boards") or [])
        if n > 30:
            print("WINDOW=%s boards=%d" % (w, n), flush=True)
            return w
    print("BOOT_FAIL: boards never loaded", flush=True)
    return None


if __name__ == "__main__":
    sys.exit(0 if boot() else 1)
