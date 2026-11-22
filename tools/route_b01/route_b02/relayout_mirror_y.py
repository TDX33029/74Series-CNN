#!/usr/bin/env python3
"""B02_TIMING relayout: mirror all component Y into the negative-Y board frame.

Baseline: B02_before_relayout.json (101 components out of board, positive Y).
J20101 stays untouched (mechanical anchor). X/rotation/layer are unchanged;
only the anchor Y is negated (a distance-preserving reflection of the whole
arrangement, so the previously verified Clearance=0 must be preserved).
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "74CNN-BRD"
DOC = "a8a7bb9eb952a5f7"
BASE = os.path.join(HERE, "B02_before_relayout.json")
PLAN = os.path.join(HERE, "B02_relayout_plan.json")
LOG = os.path.join(HERE, "_relayout_progress.jsonl")

env = dict(os.environ)
env["MSYS_NO_PATHCONV"] = "1"


def run(cmd, timeout_s=120):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout_s, env=env)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def main():
    d = json.load(open(BASE, encoding="utf-8"))
    plan = {}
    for c in d["components"]:
        des = c["designator"]
        if des == "J20101":
            continue  # mechanical anchor, do not move
        plan[des] = {
            "primitiveId": c["primitiveId"],
            "x": c["x"],
            "y": -c["y"],          # mirror into negative-Y frame
            "rotation": c["rotation"],
            "layer": c["layer"],
            "old_y": c["y"],
            "old_x": c["x"],
        }
    json.dump(plan, open(PLAN, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("plan components:", len(plan), "J20101 unchanged", flush=True)

    ok = 0
    fail = []
    for i, (des, p) in enumerate(sorted(plan.items())):
        patch = {"x": p["x"], "y": p["y"], "rotation": p["rotation"]}
        cmd = ["easyeda", "pcb", "modify", "--id", p["primitiveId"],
               "--patch", json.dumps(patch),
               "--project", PROJ, "--doc", DOC]
        for attempt in range(3):
            rc, out = run(cmd)
            if '"verified": true' in out and '"ok": true' in out:
                break
            time.sleep(1)
        good = (rc == 0 and '"verified": true' in out and '"ok": true' in out)
        if not good:
            fail.append((des, rc, out[:300]))
        else:
            ok += 1
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"des": des, "new_y": p["y"], "rc": rc,
                                "good": good, "out": out[:200]},
                               ensure_ascii=False) + "\n")
        if (i + 1) % 20 == 0:
            print("  moved %d/%d ok=%d fail=%d" % (i + 1, len(plan), ok, len(fail)),
                  flush=True)
    print("DONE ok=%d fail=%d" % (ok, len(fail)), flush=True)
    if fail:
        print("FAILURES:", json.dumps(fail[:10], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
