#!/usr/bin/env python3
"""B13_LUT_REF batch autoroute driver (single-window, serial)."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\Document\tempPrj\74Series-CNN")
OUT = ROOT / "tools" / "route_b01" / "route_b13"
WIN = "0873864c-2ef0-46af-ad1d-6b153c0f476b"
DOC = "af41eacfd0e7736e"
PROJ = "74CNN-BRD"
ENV = dict(os.environ)
ENV["MSYS_NO_PATHCONV"] = "1"
BASE = ["easyeda"]
COMMON = ["--project", PROJ, "--window", WIN, "--doc", DOC]
LOG = OUT / "_route_log.jsonl"


def run(args, timeout=600):
    p = subprocess.run(BASE + args + COMMON, cwd=str(ROOT), env=ENV,
                       capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")


def parse_obj(text):
    i = text.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[i:])[0]
    except Exception:
        return None


def gate_drc(tag):
    rc, txt = run(["pcb", "drc", "--json", "--timeout", "150"], timeout=240)
    (OUT / f"_{tag}_drc.tmp").write_text(txt, encoding="utf-8")
    o = parse_obj(txt)
    if not o:
        return {"ok": False, "reason": "drc-unparseable", "rc": rc}
    counts = o.get("counts", {}) or {}
    clearance = sum(v for k, v in counts.items() if "clearance" in k.lower())
    shorts = sum(v for k, v in counts.items() if "short" in k.lower())
    conn = counts.get("Connection Error", 0)
    return {"ok": clearance == 0 and shorts == 0, "clearance": clearance,
            "shorts": shorts, "connection": conn, "total": o.get("total"),
            "passed": o.get("passed"), "counts": counts}


def main():
    before = json.load(open(OUT / "B13_LUT_REF_before.json", encoding="utf-8"))
    import collections
    bynet = collections.defaultdict(list)
    for c in before["components"]:
        for pad in c.get("pads", []):
            if pad.get("net"):
                bynet[pad["net"]].append(c["designator"])
    power = {"GND", "+5V", "+VLED"}
    done = {f"/LUT_A{i}" for i in range(6)}
    candidate = [n for n, v in bynet.items() if len(v) >= 2 and n not in power and n not in done]

    priority = []
    for i in range(6, 16):
        priority.append(f"/LUT_A{i}")
    priority += ["LUT_AB_LATCH", "LUT_PROD_LATCH", "LUT_CE_N", "LUT_OE_N"]
    priority += [f"A{i}" for i in range(6)]
    priority += [f"/ROM_H{i}" for i in range(8)] + [f"/ROM_L{i}" for i in range(8)]
    dollar = sorted([n for n in candidate if n.startswith("$1N")],
                    key=lambda x: int(x[3:]) if x[3:].isdigit() else 0)
    priority += dollar
    rest = sorted(set(candidate) - set(priority))
    order = [n for n in priority if n in set(candidate)] + rest
    assert len(order) == len(set(order))
    batches = [order[i:i + 6] for i in range(0, len(order), 6)]
    print(f"candidate nets={len(order)} batches={len(batches)}", flush=True)

    started = time.time()
    budget_sec = 70 * 60  # leave time for final verification
    for bi, nets in enumerate(batches, start=2):
        elapsed = time.time() - started
        if elapsed > budget_sec:
            print(f"TIME BUDGET reached at batch {bi} ({elapsed/60:.1f} min); stop", flush=True)
            break
        tag = f"batch{bi:02d}"
        print(f"=== {tag} nets={nets}", flush=True)
        nl = ",".join(nets)
        rc, txt = run(["pcb", "autoroute", "--layers", "1,2,15,16,17,18",
                       "--ignore-net", "GND", "--ignore-net", "+5V", "--ignore-net", "+VLED",
                       "--net", nl], timeout=540)
        (OUT / f"_{tag}_autoroute.tmp").write_text(txt, encoding="utf-8")
        o = parse_obj(txt)
        if not o:
            print(f"  autoroute unparseable rc={rc}; STOP", flush=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"batch": bi, "nets": nets, "error": "autoroute-unparseable", "rc": rc}, ensure_ascii=False) + "\n")
            break
        router = o.get("router", {})
        created = o.get("created", {})
        print(f"  router success={router.get('success')} nets {router.get('successNetsCount')}/{router.get('totalNetsCount')} failed={router.get('failedNets')} created={created}", flush=True)

        # save
        rc2, txt2 = run(["pcb", "save"], timeout=120)
        so = parse_obj(txt2)
        saved = (so.get("result", {}) or {}).get("saved") if so else None
        # reload
        rc3, txt3 = run(["doc", "reload", DOC, "--json"], timeout=180)
        ro = parse_obj(txt3)
        reloaded = ro.get("reloaded") if ro else None
        # DRC gate
        g = gate_drc(tag)
        print(f"  save={saved} reload={ro.get('status') if ro else None} drc={g}", flush=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"batch": bi, "nets": nets, "router": router,
                                "created": created, "saved": saved, "reloaded": reloaded,
                                "gate": g}, ensure_ascii=False) + "\n")
        if not g.get("ok"):
            print(f"  GATE FAILED; stop for manual fix", flush=True)
            break
    print(f"done, elapsed={ (time.time()-started)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
