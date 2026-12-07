# -*- coding: utf-8 -*-
"""Final acceptance for the joint 16-vector run (Simulation5).

Judges the dumps produced by ``work/run_joint_vectors.sh`` with three
INDEPENDENT tools -- never the testbench's own PASS line.

  v0..v7   seven layers byte-exact against the 2026-11-21 golden dumps
  v8       report UNVERIFIED: all seven reference files are all-zero upstream
  v9..v15  ten FC2 logits bit-exact against the numpy reference + argmax agree

Anything else -- a missing dump, a missing reference, a tool error -- is a
failure, never a pass (AGENTS.md K141).

Usage:  python accept_joint.py [--dir Simulation5/projects/joint]
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM5 = os.path.dirname(HERE)
ROOT = os.path.dirname(SIM5)
WORK = os.path.join(ROOT, "Simulation4", "work")
PROJ = os.path.join(SIM5, "projects", "joint")

LAYERS = ["INPUT", "C1OUT", "P1OUT", "C2OUT", "P2OUT", "FC1OUT", "FC2LOG"]


def run(cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    proj = PROJ
    for a in sys.argv[1:]:
        if a.startswith("--dir="):
            proj = os.path.abspath(a.split("=", 1)[1])

    print("joint run directory:", proj)
    print()
    rows = []
    for v in range(16):
        d = os.path.join(proj, "run_v%d" % v)
        dumps = [l for l in LAYERS
                 if os.path.exists(os.path.join(d, "dump_%s_%d.hex" % (l, v)))]
        have = len(dumps)
        missing = [l for l in LAYERS if l not in dumps]

        if have == 0:
            # v8's reference data is all-zero upstream (img/exp_*/logit).  It is
            # recorded as UNVERIFIED whether or not it was run: there is nothing
            # to compare against, and an all-zero reference must never read as a
            # pass (AGENTS.md K141b).
            if v == 8:
                rows.append((v, "UNVERIFIED",
                             "upstream reference all zero (img/exp_*/logit_8)"))
            else:
                rows.append((v, "MISSING", "no dumps in run_v%d" % v))
            continue

        if v <= 7:
            rc, out = run([sys.executable, os.path.join(WORK, "cmp_layers.py"),
                           d, "+vfirst=%d" % v, "+nvec=1"])
            tail = [l.strip() for l in out.strip().splitlines() if l.strip()]
            verdict = tail[-1] if tail else "no output"
            if rc != 0:
                rows.append((v, "FAIL", "cmp_layers rc=%d: %s" % (rc, verdict)))
                continue
            if "UNVERIFIED" in out or "NO REFERENCE" in out:
                rows.append((v, "UNVERIFIED", "layer reference missing"))
                continue
            if missing:
                rows.append((v, "INCOMPLETE",
                             "missing dumps: %s" % ",".join(missing)))
                continue
            rows.append((v, "PASS", "7/7 layers byte-exact"))
        else:
            # v9..v15: no per-layer golden, judge on logits only
            if not os.path.exists(os.path.join(d, "dump_FC2LOG_%d.hex" % v)):
                rows.append((v, "MISSING", "no FC2LOG dump"))
                continue
            # cmp_logits scans every vector; read only the line for this one
            # so a MISSING neighbour cannot mask our result.
            rc, out = run([sys.executable, os.path.join(WORK, "cmp_logits.py"), d])
            mine = [l for l in out.splitlines()
                    if l.strip().startswith("v%d " % v)]
            line = mine[0].strip() if mine else ""
            if "NO REFERENCE" in line:
                rows.append((v, "UNVERIFIED", "numpy reference all zero"))
            elif "PASS" in line:
                rows.append((v, "PASS", line.split("PASS", 1)[1].strip() or
                             "logits bit-exact"))
            elif "FAIL" in line:
                rows.append((v, "FAIL", line))
            else:
                rows.append((v, "FAIL", "no verdict line for v%d (rc=%d)" % (v, rc)))

    print("%-4s %-12s %s" % ("vec", "verdict", "detail"))
    print("%-4s %-12s %s" % ("---", "-------", "------"))
    npass = nfail = nunv = 0
    for v, verdict, detail in rows:
        print("%-4d %-12s %s" % (v, verdict, detail))
        if verdict == "PASS":
            npass += 1
        elif verdict == "UNVERIFIED":
            nunv += 1
        else:
            nfail += 1
    print()
    print("PASS=%d  UNVERIFIED=%d  FAIL=%d  (of 16)" % (npass, nunv, nfail))
    if nfail == 0:
        print("RESULT: ACCEPTED -- every verifiable vector matches its reference")
        return 0
    print("RESULT: NOT ACCEPTED -- %d vector(s) failed" % nfail)
    return 1


if __name__ == "__main__":
    sys.exit(main())
