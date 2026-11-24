#!/usr/bin/env python3
"""EDA 卡死后一键恢复：fe律16 recover → project open → doc ls → 打开指定板。

用法: python tools/routing_batch/recover_and_open.py <板uuid>
输出最后一行为 FINAL_W=<新窗口UUID>
"""
import json
import subprocess
import sys
import time

PROJECT = "86c1d8c59be2462ebb49fab075a5c297"
PROJECT_NAME = "74CNN-BRD"


def run(args, timeout=180):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    return (p.stdout or "") + (p.stderr or "")


doc_uuid = sys.argv[1] if len(sys.argv) > 1 else ""

print("=== recover ===", flush=True)
out = run(["python", "tools/eda_recover.py", "--recover"])
print(out[-700:], flush=True)

W = None
for _ in range(20):
    h = run(["easyeda", "health"], timeout=60)
    try:
        d = json.loads(h[h.index("{"):h.rindex("}") + 1])
        ws = d.get("found", {}).get("raw", {}).get("windows", [])
    except Exception:
        ws = []
    if ws:
        W = ws[0]["windowId"]
        print("NEW W =", W, flush=True)
        break
    time.sleep(5)
if not W:
    raise SystemExit("no window after recovery")

print("=== project open ===", flush=True)
o = run(["easyeda", "project", "open", "--project-uuid", PROJECT,
         "--window", W, "--allow-discard-unsaved"])
print(o[-400:], flush=True)

for i in range(24):
    o = run(["easyeda", "doc", "ls", "--project", PROJECT_NAME, "--window", W])
    if "no openable documents" not in o and len(o.strip()) > 20:
        print("doc ls ready after %ds" % (i * 5), flush=True)
        break
    time.sleep(5)
else:
    raise SystemExit("doc ls still empty")

if doc_uuid:
    o = run(["easyeda", "doc", "open", doc_uuid, "--project", PROJECT_NAME, "--window", W])
    print("open:", o[:200], flush=True)
    o = run(["easyeda", "doc", "ready", "--project", PROJECT_NAME, "--window", W])
    print("ready:", o[:250], flush=True)

print("FINAL_W", W, flush=True)
