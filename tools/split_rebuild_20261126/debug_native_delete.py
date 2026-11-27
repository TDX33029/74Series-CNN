"""Test native sch_PrimitiveComponent.delete via debug exec."""
from __future__ import annotations

import json
import subprocess
import sys
import time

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
r = run(["easyeda", "debug", "exec", "--window", WIN, "--project", PROJ,
         "--timeout", "60", "--code",
         "return await eda.dmt_Board.copyBoard('%s').catch(e=>'ERR:'+String(e));" % src])
nb = (r.get("result") or {}).get("value")
print("copy", nb, flush=True)
time.sleep(4)
r = run(["easyeda", "board", "list", "--project", PROJ, "--window", WIN])
bs = (r.get("result") or {}).get("boards") or []
su = [b.get("schematicUuid") for b in bs if b.get("name") == nb][0]
r = run(["easyeda", "sch", "pages", "--project", PROJ, "--window", WIN])
ps = [p for p in (r.get("result") or {}).get("pages") or [] if p.get("parentSchematicUuid") == su]
for p in ps:
    r = run(["easyeda", "sch", "list", "--page", p["uuid"], "--window", WIN, "--project", PROJ])
    cs = ((r or {}).get("result") or {}).get("components") or []
    print(" page", p.get("name"), len(cs), flush=True)
    if len(cs) > 50:
        logic = p["uuid"]
        ids = [c["primitiveId"] for c in cs if c.get("primitiveId")][:3]
        print(" target ids", ids, flush=True)

code = "return await eda.sch_PrimitiveComponent.delete(%s).catch(e=>'ERR:'+String(e));" % json.dumps(ids)
print("native delete", code[:200], flush=True)
r = run(["easyeda", "debug", "exec", "--window", WIN, "--project", PROJ,
         "--timeout", "30", "--code", code])
print("delete result", r, "health", health(), flush=True)
time.sleep(3)
r = run(["easyeda", "sch", "list", "--page", logic, "--window", WIN, "--project", PROJ])
cs = ((r or {}).get("result") or {}).get("components") or []
print("after components", len(cs), "health", health(), flush=True)
