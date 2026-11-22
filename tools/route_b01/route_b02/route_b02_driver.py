#!/usr/bin/env python3
"""B02 6-layer batched signal autorouting (window-pinned, power nets excluded).

Each batch: autoroute -> save -> DRC. Hard/failed nets are logged and skipped;
no pour / power-plane / via-stitch is ever created.
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "74CNN-BRD"
DOC = "a8a7bb9eb952a5f7"
WIN = "5f9bd39e-f5b5-4f99-a343-c37a86c1dc0e"
LAYERS = "1,2,15,16,17,18"
POWER = ("GND", "+5V", "+VLED")
NETS = json.load(open(os.path.join(HERE, "_multi_pin_nets.json"), encoding="utf-8"))
PROGRESS = os.path.join(HERE, "_route_progress.jsonl")

env = dict(os.environ)
env["MSYS_NO_PATHCONV"] = "1"


def run(cmd, timeout_s=None):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout_s, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def drc_counts():
    rc, out = run(["easyeda", "pcb", "drc", "--json", "--window", WIN,
                   "--doc", DOC], timeout_s=180)
    try:
        i = out.find("{")
        d = json.JSONDecoder().raw_decode(out[i:].lstrip())[0]
        return d.get("counts", {})
    except Exception:
        return {"PARSE_ERROR": out[:200]}


def save():
    rc, out = run(["easyeda", "pcb", "save", "--window", WIN, "--doc", DOC])
    return '"saved": true' in out


def main():
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    end = int(sys.argv[2]) if len(sys.argv) > 2 else len(NETS)
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    timeout = sys.argv[4] if len(sys.argv) > 4 else "4m"

    for bi, i in enumerate(range(start, end, size), start=start // size):
        batch = NETS[i:i + size]
        assert not (set(batch) & set(POWER)), "power net in batch!"
        cmd = ["easyeda", "pcb", "autoroute", "--window", WIN, "--doc", DOC,
               "--timeout", timeout, "--optimize", "completion",
               "--layers", LAYERS]
        for pnet in POWER:
            cmd += ["--ignore-net", pnet]
        for n in batch:
            cmd += ["--net", n]
        t0 = time.time()
        rc, out = run(cmd, timeout_s=360)
        m = re.search(r'"successNetsCount":\s*(\d+)', out)
        fm = re.search(r'"failedNets":\s*\[(.*?)\]', out, re.S)
        ok = '"success": true' in out or (m is not None)
        saved = save() if ok else False
        counts = drc_counts()
        entry = {"batch": bi, "idx": i, "nets": len(batch), "rc": rc,
                 "ok": ok, "saved": saved,
                 "successNetsCount": int(m.group(1)) if m else None,
                 "failedNets": fm.group(1).strip() if fm else "",
                 "drc": counts, "secs": round(time.time() - t0, 1)}
        with open(PROGRESS, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        open(os.path.join(HERE, "_route_batch_%02d.txt" % bi), "w",
             encoding="utf-8").write("CMD: " + " ".join(cmd) + "\n\n" + out)
        print("BATCH %02d nets=%d ok=%s success=%s saved=%s secs=%s drc=%s" %
              (bi, len(batch), ok, entry["successNetsCount"], saved,
               entry["secs"], counts), flush=True)
        time.sleep(2)


if __name__ == "__main__":
    main()
