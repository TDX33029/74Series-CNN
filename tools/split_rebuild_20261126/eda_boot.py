"""Restart EDA clean and open 74CNN-BRD; return ready window id."""
from __future__ import annotations

import json
import subprocess
import sys
import time

PROJ_UUID = "86c1d8c59be2462ebb49fab075a5c297"
PAGE_UUID = "a4bb00619fed40e7"
EDA_EXE = r"C:\Program Files\lceda-pro\lceda-pro.exe"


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


def boot(kill=True):
    if kill:
        subprocess.run(["powershell", "-Command",
                        "Get-Process lceda-pro -ErrorAction SilentlyContinue | Stop-Process -Force"],
                       capture_output=True, timeout=60)
        time.sleep(4)
    subprocess.run(["powershell", "-Command", "Start-Process '%s'" % EDA_EXE],
                   capture_output=True, timeout=60)
    w = None
    for _ in range(40):
        time.sleep(5)
        ws = windows()
        for x in ws:
            if (x.get("context") or {}).get("projectName") == "74CNN-BRD":
                w = x["windowId"]
                break
        if w:
            break
        if ws:
            run(["easyeda", "project", "open", "--window", ws[0]["windowId"],
                 "--project-uuid", PROJ_UUID, "--page-uuid", PAGE_UUID,
                 "--allow-discard-unsaved"], timeout=120)
    if not w:
        print("BOOT FAIL: no window", flush=True)
        return None
    for _ in range(40):
        time.sleep(5)
        d = run(["easyeda", "board", "list", "--project", "74CNN-BRD",
                 "--window", w])
        n = len(((d or {}).get("result") or {}).get("boards") or [])
        if n > 50:
            print("BOOT READY", w, "boards", n, flush=True)
            return w
    print("BOOT FAIL: boards never loaded", flush=True)
    return None


if __name__ == "__main__":
    sys.exit(0 if boot() else 1)
