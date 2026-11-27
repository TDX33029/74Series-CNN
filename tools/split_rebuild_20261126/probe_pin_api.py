"""Probe native pin-net APIs on the current active page."""
from __future__ import annotations

import json
import subprocess
import sys

WIN = sys.argv[1]


def ejs(code):
    r = subprocess.run(["easyeda", "debug", "exec", "--window", WIN,
                        "--project", "74CNN-BRD", "--timeout", "60",
                        "--code", code], capture_output=True, timeout=90)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        d = json.loads(out[out.index("{"):out.rindex("}") + 1])
        return (d.get("result") or {}).get("value")
    except Exception:
        return out[:500]


snippets = {
    "pin_props": """const c=(await eda.sch_PrimitiveComponent.getAll())[0];
const p=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId()))[0];
const out={};for(const k of Object.getOwnPropertyNames(Object.getPrototypeOf(p))){try{out[k]=String(p[k]());}catch(e){out[k]='ERR';}}return JSON.stringify(out);""",
    "pin_net": """const c=(await eda.sch_PrimitiveComponent.getAll())[0];
const p=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId()))[0];
return JSON.stringify({num:p.getState_PinNumber(),name:p.getState_PinName?p.getState_PinName():null,net:p.getState_Net?p.getState_Net():null,keys:Object.keys(p)});""",
}
for name, code in snippets.items():
    print("==", name, "==", flush=True)
    print(str(ejs(code))[:2000], flush=True)
