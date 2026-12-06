# -*- coding: utf-8 -*-
"""Pre-flight data check for the test vectors (AGENTS.md K141b).

A vector is only worth simulating if its reference data is real.  Vector 8 in
``weights/x28s/vectors/`` is all-zero in every file (img, exp_*, logit), which
once produced ``argmax_exp=0 argmax_got=0 logits_match=yes`` -- a perfect
"match" between two zeros.

Usage:
    python check_vectors.py            # all 16
    python check_vectors.py 8 9 10     # specific vectors
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEC = os.path.join(ROOT, "weights", "x28s", "vectors")

# name -> expected line count (0 = don't care)
FILES = [
    ("img", 784), ("exp_c1", 4608), ("exp_p1", 1152), ("exp_c2", 1600),
    ("exp_p2", 400), ("exp_fc1", 32), ("logit", 10),
]


def count_nonzero(path):
    n = 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if ln and int(ln, 16) != 0:
                n += 1
    return n


def lines(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return sum(1 for ln in fh if ln.strip())


def main():
    vecs = [int(a) for a in sys.argv[1:]] or list(range(16))
    usable, empty, broken = [], [], []
    print("%-4s %-6s %-8s %-8s %-8s %-6s %-6s %-6s  verdict"
          % ("v", "img", "c1", "p1", "c2", "p2", "fc1", "logit"))
    for v in vecs:
        nz, shape_bad, missing = [], False, False
        for name, want in FILES:
            p = os.path.join(VEC, "%s_%d.hex" % (name, v))
            if not os.path.exists(p):
                missing = True
                nz.append("MISS")
                continue
            nz.append(str(count_nonzero(p)))
            if want and lines(p) != want:
                shape_bad = True
        verdict = "OK"
        if missing:
            verdict, broken = "MISSING FILES", broken
            broken.append(v)
        elif shape_bad:
            verdict = "BAD SHAPE"
            broken.append(v)
        elif all(x == "0" for x in nz):
            verdict = "ALL ZERO -> unusable as reference"
            empty.append(v)
        else:
            usable.append(v)
        print("%-4d %-6s %-8s %-8s %-8s %-6s %-6s %-6s  %s"
              % (v, nz[0], nz[1], nz[2], nz[3], nz[4], nz[5], nz[6], verdict))

    print("\nusable   : %s" % (usable if usable else "-"))
    print("all-zero : %s" % (empty if empty else "-"))
    print("broken   : %s" % (broken if broken else "-"))
    print("\n=== %d/%d vectors have usable reference data ==="
          % (len(usable), len(vecs)))
    return 0 if not empty and not broken else 1


if __name__ == "__main__":
    sys.exit(main())
