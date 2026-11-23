import json, subprocess, sys, time, os, collections

ROOT = r"D:\Document\tempPrj\74Series-CNN"
WORK = os.path.join(ROOT, ".b11_work")
W = sys.argv[1] if len(sys.argv) > 1 else "319b7af2-3253-413b-bfec-2f4095d2321a"
START_BATCH = int(sys.argv[2]) if len(sys.argv) > 2 else 2
D = "5f343c18d39c83a3"
P = "74CNN-BRD"
EXE = "easyeda"
DEADLINE_S = 90 * 60
START = time.time()

env = dict(os.environ)
env["MSYS_NO_PATHCONV"] = "1"

def run(args, outfile=None, timeout=600):
    cmd = [EXE] + args + ["--window", W, "--doc", D]
    t0 = time.time()
    cp = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, timeout=timeout)
    dt = round(time.time() - t0, 1)
    text = cp.stdout.decode("utf-8", "replace")
    err = cp.stderr.decode("utf-8", "replace")
    if outfile:
        with open(os.path.join(WORK, outfile), "w", encoding="utf-8") as f:
            f.write(text)
        with open(os.path.join(WORK, outfile + ".err"), "w", encoding="utf-8") as f:
            f.write(err)
    return cp.returncode, text, err, dt

def parse_json(text):
    try:
        return json.loads(text)
    except Exception:
        return None

def classify(violations):
    counts = collections.Counter(v.get("rule") for v in violations)
    clear = sum(n for r, n in counts.items() if r and ("clearance" in r.lower() or "间距" in r))
    conn = counts.get("Connection Error", 0)
    other = len(violations) - clear - conn
    return {"total": len(violations), "connection": conn, "clearance": clear,
            "other": other, "rules": dict(counts)}

nets = json.load(open(os.path.join(WORK, "nets.json"), encoding="utf-8"))["signal"]
batches = [nets[i:i+6] for i in range(0, len(nets), 6)]
print("total nets", len(nets), "batches", len(batches), flush=True)

logf = open(os.path.join(WORK, "batch_log.jsonl"), "a", encoding="utf-8")
for bi in range(START_BATCH, len(batches) + 1):
    if time.time() - START > DEADLINE_S:
        print("DEADLINE reached, stopping", flush=True)
        break
    group = batches[bi-1]
    tag = "%02d" % bi
    args = ["pcb", "autoroute", "--layers", "1,2,15,16,17,18", "--corner", "45",
            "--ignore-net", "GND", "--ignore-net", "+5V", "--ignore-net", "+VLED"]
    for n in group:
        args += ["--net", n]
    args += ["--timeout", "8m"]
    rc, text, err, dt = run(args, "batch_%s_autoroute.json" % tag, timeout=600)
    ar = parse_json(text)
    router = ar.get("router", {}) if ar else {}
    created = ar.get("created", {}) if ar else {}
    print("batch", tag, "rc", rc, "router", router.get("successNetsCount"), "/", router.get("totalNetsCount"),
          "failed", router.get("failedNets"), "created", created, "sec", dt, flush=True)
    if rc != 0 or not router.get("success") or created.get("tracks", 0) == 0:
        logf.write(json.dumps({"batch": bi, "nets": group, "status": "AUTOROUTE_FAIL",
                               "rc": rc, "router": router, "err": err[:1000]}, ensure_ascii=False) + "\n")
        logf.flush()
        print("STOP: autoroute failed", flush=True)
        break

    rc, text, err, dt = run(["pcb", "save"], timeout=180)
    if rc != 0:
        print("STOP: save failed", err[:500], flush=True)
        break
    cp = subprocess.run([EXE, "doc", "reload", D, "--project", P, "--window", W],
                        cwd=ROOT, env=env, capture_output=True, timeout=300)
    if cp.returncode != 0:
        print("STOP: reload failed", cp.stderr.decode("utf-8", "replace")[:500], flush=True)
        break

    rc, text, err, dt = run(["pcb", "drc", "--json", "--timeout", "180"],
                            "drc_%s.json" % tag, timeout=300)
    dd = parse_json(text)
    if dd is None:
        print("STOP: drc unparseable", err[:500], flush=True)
        break
    clas = classify(dd.get("violations", []))
    gate = clas["clearance"] == 0 and clas["other"] == 0
    print("   drc", clas, "gate", "PASS" if gate else "FAIL", flush=True)
    logf.write(json.dumps({"batch": bi, "nets": group, "router": router, "created": created,
                           "drc": clas, "gate": "PASS" if gate else "FAIL",
                           "autoroute_sec": dt}, ensure_ascii=False) + "\n")
    logf.flush()
    if not gate:
        print("STOP: DRC gate failed at batch", tag, flush=True)
        break

print("DONE elapsed", round(time.time()-START, 1), flush=True)
logf.close()
