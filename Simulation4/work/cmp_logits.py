# -*- coding: utf-8 -*-
"""Independent check of FC2 logits against the numpy reference.

The 2026-11-21 golden run only dumped per-layer data for vectors 0..7
(AGENTS.md K142), so vectors 8..15 have no layer-level reference.  For those,
the strongest available check is the final logits against
``weights/x28s/vectors/logit_<v>.hex`` -- produced by the numpy model, entirely
independent of any Verilog.

Signature convention: the reference file holds ten 32-bit words, one per line,
in the *unsigned* hex form of a two's-complement int32.  The DUT dumps
``dump_FC2LOG_<v>.hex`` as 40 bytes little-endian, also int32.

Usage:
    python cmp_logits.py <sim_dir> [+vfirst=N +nvec=N]

Exit code 0 only when every vector's 10 logits match the numpy reference and
the argmax agrees.  A vector whose reference is all zeros is reported
``NO REFERENCE`` and never counted as a pass (K141b).
"""
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEC = os.path.join(ROOT, "weights", "x28s", "vectors")


def ref_logits(v):
    path = os.path.join(VEC, "logit_%d.hex" % v)
    if not os.path.exists(path):
        return None
    vals = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if ln:
                vals.append(int(ln, 16))
    out = [x - (1 << 32) if x >= (1 << 31) else x for x in vals]
    return out


def dump_logits(sim_dir, v):
    path = os.path.join(sim_dir, "dump_FC2LOG_%d.hex" % v)
    if not os.path.exists(path):
        return None
    raw = bytearray()
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if ln:
                raw.append(int(ln, 16) & 0xFF)
    if len(raw) < 40:
        return list(raw)          # short dump: report as-is, caller flags length
    return list(struct.unpack("<10i", bytes(raw[:40])))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("+")]
    opts = dict(a[1:].split("=", 1) for a in sys.argv[1:] if a.startswith("+"))
    sim_dir = args[0] if args else os.path.join(ROOT, "Simulation4", "sim_v1_8")
    if not os.path.isabs(sim_dir):
        sim_dir = os.path.join(ROOT, sim_dir)
    vfirst = int(opts.get("+vfirst", 0))
    nvec = int(opts.get("+nvec", 16))

    npass = nfail = nref = 0
    for v in range(vfirst, vfirst + nvec):
        want = ref_logits(v)
        got = dump_logits(sim_dir, v)
        if want is None:
            print("v%-2d  NO REFERENCE FILE" % v)
            nref += 1
            continue
        if all(x == 0 for x in want):
            print("v%-2d  NO REFERENCE (numpy logits all zero -- data defect, "
                  "not a pass)" % v)
            nref += 1
            continue
        if got is None:
            print("v%-2d  MISSING dump_FC2LOG_%d.hex" % (v, v))
            nfail += 1
            continue
        if len(got) != len(want):
            print("v%-2d  FAIL length %d vs ref %d" % (v, len(got), len(want)))
            nfail += 1
            continue
        diff = [i for i in range(len(want)) if got[i] != want[i]]
        exp_am = max(range(len(want)), key=lambda i: want[i])
        got_am = max(range(len(got)), key=lambda i: got[i])
        if diff:
            nfail += 1
            print("v%-2d  FAIL %d/10 logits differ  argmax %d vs %d"
                  % (v, len(diff), got_am, exp_am))
            for i in diff[:6]:
                print("        [%d] ref %d  got %d" % (i, want[i], got[i]))
        else:
            npass += 1
            print("v%-2d  PASS 10/10 logits exact  argmax %d" % (v, exp_am))

    total = npass + nfail
    print("\n=== SUMMARY: %d/%d verified vectors logits exact%s ==="
          % (npass, total, "" if not nref else
             "  (%d vector(s) NO REFERENCE)" % nref))
    return 0 if (nfail == 0 and nref == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
