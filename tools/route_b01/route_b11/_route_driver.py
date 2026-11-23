#!/usr/bin/env python3
"""B11-2_BUSFAB: serial 6-net batch autoroute on 6 layers with per-batch DRC gate."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\Document\tempPrj\74Series-CNN")
BASE = ROOT / "tools" / "route_b01" / "route_b11"
WIN = "319b7af2-3253-413b-bfec-2f4095d2321a"  # recovered window (original 1093c08f-... dropped after b17)
DOC = "2e26629e9e9ccc81"
PROJ = "74CNN-BRD"
LAYERS = "1,2,15,16,17,18"
IGNORE = ["GND", "+5V", "+VLED"]
COMMON = ["--project", PROJ, "--window", WIN, "--doc", DOC]
LOG = BASE / "_progress.jsonl"
BUDGET_SEC = 62 * 60  # 62 min routing; leaves >25 min for final verification

ENV = dict(os.environ)
ENV["MSYS_NO_PATHCONV"] = "1"


def run(args, timeout):
    t0 = time.time()
    try:
        r = subprocess.run(["easyeda"] + args, cwd=str(ROOT), env=ENV,
                           capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        return (r.stdout or "") + (("\n" + r.stderr) if r.stderr else ""), r.returncode, time.time() - t0
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") + (e.stderr or "")
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return out, "TIMEOUT", time.time() - t0


def parse_obj(text):
    dec = json.JSONDecoder()
    i = 0
    while i < len(text):
        j = text.find("{", i)
        if j < 0:
            return None
        try:
            return dec.raw_decode(text[j:])[0]
        except Exception:
            i = j + 1
    return None


def write(path, text):
    (BASE / path).write_text(text, encoding="utf-8")


def connector_lost(txt):
    return ("NO_CONNECTOR" in txt or "no EasyEDA connector" in txt or
            "DISPATCH_FAILED" in txt or "document.current" in txt and "fail" in txt.lower())


def main():
    batches = json.load(open(BASE / "_batches.json", encoding="utf-8"))
    prog = []
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    prog.append(json.loads(line))
                except Exception:
                    pass
    done = {r["batch"] for r in prog if r.get("gate", {}).get("ok") and r.get("saved") is True}
    failed_prev = sorted({n for r in prog for n in r.get("failedNets", []) if n})
    start_all = time.time()
    print("resume: done=%s of %s; prior failed nets=%s" % (sorted(done), len(batches), failed_prev), flush=True)

    for idx, nets in enumerate(batches):
        if idx in done:
            print("skip done batch", idx, flush=True)
            continue
        if time.time() - start_all > BUDGET_SEC:
            print("TIME BUDGET reached; stop with remaining batches", flush=True)
            break
        tag = "b%02d" % idx
        t0 = time.time()
        args = ["pcb", "autoroute", "--layers", LAYERS, "--timeout", "9m"]
        for n in IGNORE:
            args += ["--ignore-net", n]
        for n in nets:
            args += ["--net", n]
        args += COMMON
        out, rc, dt = run(args, 600)
        write("_%s_autoroute.txt" % tag, out)
        if connector_lost(out):
            print("CONNECTOR LOST in batch %d - STOP. Need eda_recover.py --recover" % idx, flush=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"batch": idx, "nets": nets, "error": "connector-lost", "rc": rc},
                                   ensure_ascii=False) + "\n")
            return
        obj = parse_obj(out)
        router = obj.get("router", {}) if isinstance(obj, dict) else {}
        created = obj.get("created", {}) if isinstance(obj, dict) else {}
        if not router:
            print("AUTOROUTE UNPARSEABLE batch %d rc=%s - STOP" % (idx, rc), flush=True)
            print(out[-800:], flush=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"batch": idx, "nets": nets, "error": "autoroute-unparseable", "rc": rc},
                                   ensure_ascii=False) + "\n")
            return
        succ = router.get("successNetsCount")
        total = router.get("totalNetsCount")
        failed = router.get("failedNets") or []
        print("  %s router %s/%s failed=%s created=%s (%.1fs)" %
              (tag, succ, total, failed, created, dt), flush=True)

        # mandatory gate: save -> doc reload -> DRC
        sout, src, _ = run(["pcb", "save"] + COMMON, 180)
        write("_%s_save.txt" % tag, sout)
        so = parse_obj(sout)
        saved = (so.get("result", {}) or {}).get("saved") if so else None
        rout, rrc, _ = run(["doc", "reload", DOC, "--project", PROJ, "--window", WIN], 240)
        write("_%s_reload.txt" % tag, rout)

        dout, drc_rc, _ = run(["pcb", "drc", "--json", "--timeout", "150"] + COMMON, 300)
        write("_%s_drc.json" % tag, dout)
        dobj = parse_obj(dout)
        gate = {"ok": False}
        if isinstance(dobj, dict) and "counts" in dobj:
            counts = dobj.get("counts", {}) or {}
            clearance = sum(int(v) for k, v in counts.items() if "clearance" in str(k).lower())
            shorts = sum(int(v) for k, v in counts.items() if "short" in str(k).lower())
            conn = counts.get("Connection Error", 0)
            gate = {"ok": clearance == 0 and shorts == 0 and saved is True,
                    "clearance": clearance, "shorts": shorts, "connection": conn,
                    "passed": dobj.get("passed"), "total": dobj.get("total"),
                    "counts": counts, "drc_rc": drc_rc}
        else:
            gate = {"ok": False, "reason": "drc-unparseable", "snippet": dout[-500:]}
        rec = {"batch": idx, "nets": nets, "router": {"success": router.get("success"),
               "successNetsCount": succ, "totalNetsCount": total, "failedNets": failed},
               "created": created, "saved": saved, "save_rc": src, "reload_rc": rrc,
               "gate": gate, "elapsed": round(time.time() - t0, 1)}
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("  %s saved=%s gate=ok:%s clr=%s short=%s conn=%s elapsed=%.1fs" %
              (tag, saved, gate.get("ok"), gate.get("clearance"),
               gate.get("shorts"), gate.get("connection"), rec["elapsed"]), flush=True)
        if not gate.get("ok"):
            print("GATE FAILED in batch %d - STOP for manual fix: %s" % (idx, gate), flush=True)
            return

    print("ALL BATCHES DONE elapsed=%.1f min" % ((time.time() - start_all) / 60), flush=True)


if __name__ == "__main__":
    main()
