#!/usr/bin/env python3
"""B13_LUT_REF resume batch autoroute after EDA recovery (new window)."""
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(r"D:\Document\tempPrj\74Series-CNN")
OUT = ROOT / "tools" / "route_b01" / "route_b13"
WIN = "f28ea04a-8bbf-4bf5-96ea-aa81ebbc3a65"
DOC = "af41eacfd0e7736e"
PROJ = "74CNN-BRD"
ENV = dict(os.environ)
ENV["MSYS_NO_PATHCONV"] = "1"
COMMON = ["--project", PROJ, "--window", WIN, "--doc", DOC]
LOG = OUT / "_route_log.jsonl"


def run(args, timeout=600):
    p = subprocess.run(["easyeda"] + args + COMMON, cwd=str(ROOT), env=ENV,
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
    for attempt in (1, 2):
        rc, txt = run(["pcb", "drc", "--json", "--timeout", "150"], timeout=240)
        (OUT / f"_{tag}_drc{attempt}.tmp").write_text(txt, encoding="utf-8")
        o = parse_obj(txt)
        if o and "counts" in o:
            counts = o.get("counts", {}) or {}
            clearance = sum(v for k, v in counts.items() if "clearance" in k.lower())
            shorts = sum(v for k, v in counts.items() if "short" in k.lower())
            conn = counts.get("Connection Error", 0)
            return {"ok": clearance == 0 and shorts == 0, "clearance": clearance,
                    "shorts": shorts, "connection": conn, "total": o.get("total"),
                    "passed": o.get("passed"), "counts": counts, "attempt": attempt}
        time.sleep(6)
    return {"ok": False, "reason": "drc-unparseable", "rc": rc}


def main():
    before = json.load(open(OUT / "B13_LUT_REF_before.json", encoding="utf-8"))
    import collections
    bynet = collections.defaultdict(list)
    for c in before["components"]:
        for pad in c.get("pads", []):
            if pad.get("net"):
                bynet[pad["net"]].append(c["designator"])
    power = {"GND", "+5V", "+VLED"}
    candidate = {n for n, v in bynet.items() if len(v) >= 2 and n not in power}
    logged = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    done = set()
    for e in logged:
        if e.get("saved") is True:
            done.update(e.get("nets", []))
    # batch 1 was done before the log existed
    done.update({f"/LUT_A{i}" for i in range(6)})
    remaining = candidate - done
    print(f"candidate={len(candidate)} done={len(done & candidate)} remaining={len(remaining)}", flush=True)

    cand_priority = ([f"/LUT_A{i}" for i in range(6, 16)]
                     + ["LUT_AB_LATCH", "LUT_PROD_LATCH", "LUT_CE_N", "LUT_OE_N"]
                     + [f"A{i}" for i in range(6)]
                     + [f"/ROM_H{i}" for i in range(8)] + [f"/ROM_L{i}" for i in range(8)])
    cand_priority += sorted([n for n in remaining if n.startswith("$1N")],
                            key=lambda x: int(x[3:]) if x[3:].isdigit() else 0)
    priority = [n for n in cand_priority if n in remaining]
    order = priority + sorted(remaining - set(priority))
    batches = [order[i:i + 6] for i in range(0, len(order), 6)]
    print(f"remaining batches={len(batches)}: {batches}", flush=True)

    started = time.time()
    budget = 55 * 60
    for bi, nets in enumerate(batches, start=17):
        if time.time() - started > budget:
            print("TIME BUDGET reached; stop", flush=True)
            break
        tag = f"batch{bi:02d}"
        print(f"=== {tag} nets={nets}", flush=True)
        rc, txt = run(["pcb", "autoroute", "--layers", "1,2,15,16,17,18",
                       "--ignore-net", "GND", "--ignore-net", "+5V", "--ignore-net", "+VLED",
                       "--net", ",".join(nets)], timeout=540)
        (OUT / f"_{tag}_autoroute.tmp").write_text(txt, encoding="utf-8")
        o = parse_obj(txt)
        if not o or "router" not in o:
            print(f"  autoroute unparseable rc={rc}; STOP", flush=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"batch": bi, "nets": nets, "error": "autoroute-unparseable", "rc": rc}, ensure_ascii=False) + "\n")
            break
        router, created = o.get("router", {}), o.get("created", {})
        print(f"  router {router.get('successNetsCount')}/{router.get('totalNetsCount')} failed={router.get('failedNets')} created={created}", flush=True)
        rc2, txt2 = run(["pcb", "save"], timeout=120)
        so = parse_obj(txt2)
        saved = (so.get("result", {}) or {}).get("saved") if so else None
        rc3, txt3 = run(["doc", "reload", DOC, "--json"], timeout=180)
        ro = parse_obj(txt3)
        g = gate_drc(tag)
        print(f"  saved={saved} reload={ro.get('status') if ro else None} gate={g}", flush=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"batch": bi, "nets": nets, "router": router,
                                "created": created, "saved": saved,
                                "reloaded": ro.get("reloaded") if ro else None,
                                "gate": g}, ensure_ascii=False) + "\n")
        if not g.get("ok") or saved is not True:
            print("  GATE/SAVE FAILED; stop", flush=True)
            break
    print(f"done elapsed={(time.time()-started)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
