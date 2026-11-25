import json, subprocess, datetime, os, sys

ROOT = os.getcwd()
RUNNER = "tools/routing_batch/applied/B09-2_FC2/chunk_logs/_run_chunk.sh"
LOGDIR = "tools/routing_batch/applied/B09-2_FC2/chunk_logs"
PROGRESS = LOGDIR + "/progress.jsonl"
MANIFEST = "tools/routing_batch/plans/B09-2_FC2/chunks/manifest.json"

manifest = json.load(open(MANIFEST, encoding="utf-8"))
netcounts = [len(c["nets"]) for c in manifest]
cum = netcounts[0]  # chunk 01 already done

def log(line):
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(json.dumps(line, ensure_ascii=False), flush=True)

for i in range(2, 28):
    idx = "%02d" % i
    print("===== DRIVER chunk %s %s =====" % (idx, datetime.datetime.now().isoformat(timespec="seconds")), flush=True)
    p = subprocess.run(["bash", RUNNER, idx], cwd=ROOT, capture_output=True, text=True, timeout=1800)
    out = (p.stdout or "") + (p.stderr or "")
    drv = LOGDIR + "/chunk_%s_driver.log" % idx
    with open(drv, "w", encoding="utf-8") as f:
        f.write(out)
    # parse apply result
    apply_result = {}
    try:
        s = open(LOGDIR + "/chunk_%s_apply.log" % idx, encoding="utf-8").read()
        apply_result = json.JSONDecoder().raw_decode(s[s.index("{"):])[0]
    except Exception as e:
        apply_result = {"parse_error": str(e)}
    ok = (p.returncode == 0 and apply_result.get("ok") is True and apply_result.get("reconciled") is True)
    cum += netcounts[i-1] if ok else 0
    line = {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"),
        "chunk": idx, "nets": netcounts[i-1], "cumulative_nets": cum,
        "window": "1a8490d1-3bbf-4194-b49a-676742b6799e",
        "result": "PASS" if ok else "FAIL",
        "exit": p.returncode,
        "apply_ok": apply_result.get("ok"), "reconciled": apply_result.get("reconciled"),
        "linesCreated": apply_result.get("linesCreated"), "viasCreated": apply_result.get("viasCreated"),
        "mismatches": len(apply_result.get("mismatches", [])),
        "anomaly": None if ok else "apply gate failed; see chunk_%s_apply.log" % idx,
    }
    log(line)
    print(out, flush=True)
    if not ok:
        print("STOP: chunk %s failed; no save for this chunk. Driver halted." % idx, flush=True)
        sys.exit(20)

print("ALL CHUNKS 02..27 APPLIED SUCCESSFULLY", flush=True)
