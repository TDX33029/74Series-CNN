"""Delete junk retry-copy boards (native API, verified via board list)."""
from __future__ import annotations

import json
import subprocess
import sys
import time

WIN = sys.argv[1]
junk = json.load(open("tools/split_rebuild_20261126/reports/junk_boards.json",
                      encoding="utf-8"))


def ejs(code):
    r = subprocess.run(["easyeda", "debug", "exec", "--window", WIN,
                        "--project", "74CNN-BRD", "--timeout", "30", "--code", code],
                       capture_output=True, timeout=60)
    s = r.stdout.decode("utf-8", errors="replace")
    try:
        d = json.loads(s[s.index("{"):s.rindex("}") + 1])
        return (d.get("result") or {}).get("value")
    except Exception:
        return None


def board_names():
    r = subprocess.run(["easyeda", "board", "list", "--project", "74CNN-BRD",
                        "--window", WIN], capture_output=True, timeout=120)
    s = r.stdout.decode("utf-8", errors="replace")
    try:
        d = json.loads(s[s.index("{"):s.rindex("}") + 1])
        return {b.get("name") for b in (d.get("result") or {}).get("boards") or []}
    except Exception:
        return set()


ok = fail = 0
for i, name in enumerate(junk, 1):
    v = ejs("return await eda.dmt_Board.deleteBoard('%s').catch(e=>'ERR:'+String(e));" % name)
    if v is True:
        ok += 1
    else:
        fail += 1
    if i % 10 == 0:
        print("deleted", i, "ok", ok, "fail", fail, flush=True)
    time.sleep(0.3)
print("deleted total", ok, "fail", fail, flush=True)
time.sleep(3)
left = board_names()
print("remaining junk", [n for n in junk if n in left], flush=True)
