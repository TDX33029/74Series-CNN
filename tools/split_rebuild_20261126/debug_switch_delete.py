"""Test: copy, switch to logic page via doc open, then native delete."""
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


def ejs(code):
    d = run(["easyeda", "debug", "exec", "--window", WIN, "--project", PROJ,
             "--timeout", "30", "--code", code])
    return ((d or {}).get("result") or {}).get("value") if d and d.get("ok") else None


def comps():
    v = ejs("return JSON.stringify((await eda.sch_PrimitiveComponent.getAll()).filter(c=>c.getState_ComponentType()!=='sheet').map(c=>({d:c.getState_Designator(),id:c.getState_PrimitiveId()})));")
    return json.loads(v) if v else []


src = "B06-4_CONV2"
nb = ejs("return await eda.dmt_Board.copyBoard('%s').catch(e=>'ERR:'+String(e));" % src)
print("copy", nb, flush=True)
time.sleep(5)
print("active comps right after copy", len(comps()), flush=True)

d = run(["easyeda", "board", "list", "--project", PROJ, "--window", WIN])
su = [b.get("schematicUuid") for b in ((d or {}).get("result") or {}).get("boards") or []
      if b.get("name") == nb][0]
d = run(["easyeda", "sch", "pages", "--project", PROJ, "--window", WIN])
ps = [p for p in ((d or {}).get("result") or {}).get("pages") or [] if p.get("parentSchematicUuid") == su]
print("pages", [(p["uuid"][:8], p.get("name")) for p in ps], flush=True)
logic = ps[0]["uuid"] if "conv" in str(ps[0].get("name", "")).lower() else ps[1]["uuid"]
print("open logic page", logic, flush=True)
run(["easyeda", "doc", "open", logic, "--window", WIN, "--project", PROJ])
for wait in [3, 6, 10]:
    time.sleep(wait)
    cs = comps()
    print("after wait", wait, "comps", len(cs), flush=True)
    if len(cs) > 50:
        break
ids = [c["id"] for c in cs if c.get("id")][:3]
print("delete ids", ids, flush=True)
for code in [
    "return String(await eda.sch_PrimitiveComponent.delete(%s));" % json.dumps(ids),
    "return await eda.sch_PrimitiveComponent.delete(%s).catch(e=>'ERR:'+String(e));" % json.dumps(ids),
]:
    v = ejs(code)
    print("delete via", code[:45], "->", v, "comps now", len(comps()), flush=True)
