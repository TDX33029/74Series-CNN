"""Step-by-step debug of copy + delete for one board."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "74CNN-BRD"
WIN = sys.argv[1]


def run(args, timeout=120):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        return json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        return None


def health():
    d = run(["easyeda", "health"])
    return bool(d and d.get("found", {}).get("raw", {}).get("windows"))


src = "B06-4_CONV2"
print("copy...", flush=True)
r = run(["easyeda", "debug", "exec", "--window", WIN, "--project", PROJ,
         "--timeout", "60", "--code",
         "return await eda.dmt_Board.copyBoard('%s').catch(e=>'ERR:'+String(e));" % src])
print("copy result", r, flush=True)
if not r or not r.get("ok"):
    sys.exit(1)
nb = (r.get("result") or {}).get("value")
print("new board", nb, flush=True)
time.sleep(4)
r = run(["easyeda", "board", "list", "--project", PROJ, "--window", WIN])
bs = (r.get("result") or {}).get("boards") or []
su = [b.get("schematicUuid") for b in bs if b.get("name") == nb][0]
r = run(["easyeda", "sch", "pages", "--project", PROJ, "--window", WIN])
ps = [p for p in (r.get("result") or {}).get("pages") or [] if p.get("parentSchematicUuid") == su]
print("pages", [(p.get("uuid"), p.get("name")) for p in ps], flush=True)
for p in ps:
    r = run(["easyeda", "sch", "list", "--page", p["uuid"], "--window", WIN, "--project", PROJ])
    cs = ((r or {}).get("result") or {}).get("components") or []
    print(" ", p.get("name"), len(cs), flush=True)

# pick largest page
counts = {}
for p in ps:
    r = run(["easyeda", "sch", "list", "--page", p["uuid"], "--window", WIN, "--project", PROJ])
    cs = ((r or {}).get("result") or {}).get("components") or []
    counts[p["uuid"]] = [(c.get("designator"), c.get("primitiveId")) for c in cs if c.get("designator")]
logic = max(counts, key=lambda u: len(counts[u]))
print("logic page", logic, "parts", len(counts[logic]), flush=True)

# delete one at a time, health check each
ref_pid = counts[logic]
for i, (ref, pid) in enumerate(ref_pid[:10]):
    r = run(["easyeda", "sch", "prim-delete", "--ids", pid, "--doc", logic,
             "--window", WIN, "--project", PROJ])
    print("del", i, ref, pid[:8], "ok", (r or {}).get("ok"), "health", health(), flush=True)
    if not health():
        print("CONNECTOR DIED at", i, flush=True)
        break
    time.sleep(1)
