#!/usr/bin/env python3
"""Route the remaining hard nets one-by-one with a short timeout; skip failures."""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = "5f9bd39e-f5b5-4f99-a343-c37a86c1dc0e"
DOC = "a8a7bb9eb952a5f7"
LAYERS = "1,2,15,16,17,18"
POWER = ("GND", "+5V", "+VLED")
NETS = json.load(open(os.path.join(HERE, "_multi_pin_nets.json"), encoding="utf-8"))
env = dict(os.environ)
env["MSYS_NO_PATHCONV"] = "1"


def run(cmd, timeout_s=None):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout_s, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def wait_settle():
    """Wait until the window accepts a fresh read (pending write resolves)."""
    for _ in range(12):
        rc, out = run(["easyeda", "pcb", "drc", "--json", "--window", WIN,
                       "--doc", DOC], timeout_s=60)
        if '"counts"' in out:
            return out
        time.sleep(5)
    return ""


def main():
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 84
    end = int(sys.argv[2]) if len(sys.argv) > 2 else 108
    budget = sys.argv[3] if len(sys.argv) > 3 else "75s"
    results = []
    for i in range(start, end):
        net = NETS[i]
        cmd = ["easyeda", "pcb", "autoroute", "--window", WIN, "--doc", DOC,
               "--timeout", budget, "--optimize", "completion",
               "--layers", LAYERS]
        for p in POWER:
            cmd += ["--ignore-net", p]
        cmd += ["--net", net]
        t0 = time.time()
        rc, out = run(cmd, timeout_s=120)
        ok = ('"success": true' in out) or ('"successNetsCount": 1' in out)
        if not ok:
            wait_settle()
        saved = False
        if ok:
            rc2, o2 = run(["easyeda", "pcb", "save", "--window", WIN, "--doc", DOC])
            saved = '"saved": true' in o2
        results.append({"i": i, "net": net, "ok": ok, "saved": saved,
                        "secs": round(time.time() - t0, 1)})
        print("NET %3d %-12s ok=%-5s saved=%-5s %ss" %
              (i, net, ok, saved, results[-1]["secs"]), flush=True)
        open(os.path.join(HERE, "_hard_net_results.json"), "w",
             encoding="utf-8").write(json.dumps(results, ensure_ascii=False, indent=1))
        time.sleep(1)
    print("DONE ok=%d fail=%d" % (sum(r["ok"] for r in results),
                                  sum(not r["ok"] for r in results)), flush=True)


if __name__ == "__main__":
    main()
