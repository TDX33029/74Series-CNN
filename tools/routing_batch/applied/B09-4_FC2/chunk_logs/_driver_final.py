#!/usr/bin/env python3
"""Final driver: chunks 05..28 serial. Auto-recovers connector on failure (2 retries)."""
import json
import os
import subprocess
import datetime
import sys
import re

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = r"D:\Document\tempPrj\74Series-CNN"
LOGDIR = os.path.join(ROOT, "tools", "routing_batch", "applied", "B09-4_FC2", "chunk_logs")
CHUNKRUN = os.path.join(LOGDIR, "_run_chunk.sh")
PROGRESS = os.path.join(LOGDIR, "progress.jsonl")
MANIFEST = os.path.join(ROOT, "tools", "routing_batch", "plans", "B09-4_FC2", "chunks", "manifest.json")
BASH = r"C:\Program Files\Git\usr\bin\bash.exe"
DOC = "357e1e067f4cd1fb"
WINDOW = sys.argv[1] if len(sys.argv) > 1 else "f20ef3c4-f4c9-402a-9903-dd29b5d8a8fc"
start = int(sys.argv[2]) if len(sys.argv) > 2 else 5
end = int(sys.argv[3]) if len(sys.argv) > 3 else 28

manifest = json.load(open(MANIFEST, encoding="utf-8"))
netcounts = [len(c["nets"]) for c in manifest]


def log(line):
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(json.dumps(line, ensure_ascii=False), flush=True)


def health_window():
    try:
        p = subprocess.run(["easyeda", "health", "--project", "74CNN-BRD"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        d = json.JSONDecoder().raw_decode(p.stdout[p.stdout.index("{"):])[0]
        for w in d.get("found", {}).get("raw", {}).get("windows", []):
            if w.get("context", {}).get("documentUuid") == DOC:
                return w["windowId"]
    except Exception:
        pass
    return None


def recover():
    print("=== RECOVER ===", flush=True)
    p = subprocess.run([sys.executable, "tools/routing_batch/recover_and_open.py", DOC], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    out = (p.stdout or "") + (p.stderr or "")
    with open(os.path.join(LOGDIR, "_final_recover_%s.log" % datetime.datetime.now().strftime("%H%M%S")), "w", encoding="utf-8") as f:
        f.write(out)
    m = re.search(r"FINAL_W (\S+)", out)
    return m.group(1) if m else health_window()


def cum_nets():
    cum = 0
    if os.path.exists(PROGRESS):
        for ln in open(PROGRESS, encoding="utf-8"):
            try:
                o = json.loads(ln)
                if o.get("result") == "PASS" and isinstance(o.get("cumulative_nets"), int):
                    cum = o.get("cumulative_nets", cum)
            except Exception:
                pass
    return cum


for i in range(start, end + 1):
    idx = "%02d" % i
    label = "chunk_" + idx
    nets = netcounts[i - 1]
    print("===== FINAL DRIVER %s %s =====" % (idx, datetime.datetime.now().isoformat(timespec="seconds")), flush=True)
    for attempt in range(3):
        w = health_window() or WINDOW
        WINDOW = w
        try:
            p = subprocess.run([BASH, CHUNKRUN, idx, w], cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=1800)
            rc, out = p.returncode, (p.stdout or "") + (p.stderr or "")
        except subprocess.TimeoutExpired:
            rc, out = 124, "DRIVER TIMEOUT 1800s"
        with open(os.path.join(LOGDIR, "%s_final_driver.log" % label), "w", encoding="utf-8") as f:
            f.write(out)
        ar = {}
        try:
            s = open(os.path.join(LOGDIR, "%s_apply.log" % label), encoding="utf-8").read()
            ar = json.JSONDecoder().raw_decode(s[s.index("{"):])[0]
        except Exception as e:
            ar = {"parse_error": str(e)}
        ok = (rc == 0 and ar.get("ok") is True and ar.get("reconciled") is True)
        if ok:
            log({"ts": datetime.datetime.now().isoformat(timespec="seconds"), "chunk": idx,
                 "nets": nets, "cumulative_nets": cum_nets() + nets, "window": w,
                 "result": "PASS", "exit": rc, "apply_ok": ar.get("ok"), "reconciled": ar.get("reconciled"),
                 "linesCreated": ar.get("linesCreated"), "viasCreated": ar.get("viasCreated"),
                 "mismatches": len(ar.get("mismatches", [])), "anomaly": None, "attempt": attempt + 1})
            print(out, flush=True)
            break
        print("attempt %d failed: rc=%s ok=%s recon=%s mismatches=%s" %
              (attempt + 1, rc, ar.get("ok"), ar.get("reconciled"), len(ar.get("mismatches", []))), flush=True)
        print(out[-1500:], flush=True)
        if attempt < 2:
            WINDOW = recover() or w
    else:
        log({"ts": datetime.datetime.now().isoformat(timespec="seconds"), "chunk": idx,
             "nets": nets, "cumulative_nets": cum_nets(), "window": WINDOW, "result": "FAIL",
             "exit": rc, "apply_ok": ar.get("ok"), "reconciled": ar.get("reconciled"),
             "linesCreated": ar.get("linesCreated"), "viasCreated": ar.get("viasCreated"),
             "mismatches": len(ar.get("mismatches", [])),
             "anomaly": "apply gate failed after 3 attempts; see %s_apply.log" % label})
        print("STOP: %s failed after retries; no save. Driver halted." % idx, flush=True)
        sys.exit(20)

print("FINAL ALL DONE (%02d..%02d)" % (start, end), flush=True)
