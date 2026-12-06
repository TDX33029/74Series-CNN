# -*- coding: utf-8 -*-
"""Compare layer dumps byte-for-byte against the accepted 2026-11-21 reference.

The 2026-11-21 run produced 16/16 vectors byte-exact at every layer, so its
``dump_*.hex`` files are the ground truth for this project.  Any difference
here localises a break to one pipeline stage instead of "logits wrong".

Usage:
    python cmp_layers.py <sim_dir> [+vfirst=N +nvec=N]

Exit code 0 only when every layer of every compared vector matches.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REF = os.path.join(ROOT, "Simulation", "rtl")
LAYERS = ["INPUT", "C1OUT", "P1OUT", "C2OUT", "P2OUT", "FC1OUT", "FC2LOG"]


def load(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return [ln.strip().lower() for ln in f if ln.strip()]


def main():
    sim = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, "Simulation4", "sim_smoke")
    vfirst, nvec = 0, 1
    for a in sys.argv[2:]:
        if a.startswith("+vfirst="):
            vfirst = int(a.split("=", 1)[1])
        elif a.startswith("+nvec="):
            nvec = int(a.split("=", 1)[1])

    bad_vectors = 0
    unverified = 0
    for v in range(vfirst, vfirst + nvec):
        print("=== vector %d ===" % v)
        vbad = 0
        npass = 0
        nref = 0
        for layer in LAYERS:
            ref = os.path.join(REF, "dump_%s_%d.hex" % (layer, v))
            got = os.path.join(sim, "dump_%s_%d.hex" % (layer, v))
            if not os.path.exists(ref):
                # No golden data => nothing was verified.  Never call this PASS:
                # an earlier version did, and a run with a missing init/ dir
                # (all-zero inputs) was scored "ALL LAYERS PASS".
                print("  %-8s NO REFERENCE -- not verified" % layer)
                continue
            nref += 1
            if not os.path.exists(got):
                print("  %-8s MISSING (sim did not dump)" % layer)
                vbad += 1
                continue
            a, b = load(ref), load(got)
            n = min(len(a), len(b))
            diff = [i for i in range(n) if a[i] != b[i]]
            if len(a) != len(b):
                print("  %-8s length %d vs ref %d" % (layer, len(b), len(a)))
                vbad += 1
            if diff:
                nz_ref = sum(1 for x in a if x != "00")
                nz_got = sum(1 for x in b if x != "00")
                print("  %-8s FAIL  %d/%d bytes differ  (nonzero ref %d / got %d)"
                      % (layer, len(diff), n, nz_ref, nz_got))
                for i in diff[:6]:
                    print("        [%4d] ref %s  got %s" % (i, a[i], b[i]))
                vbad += 1
            elif not diff and len(a) == len(b):
                npass += 1
                print("  %-8s PASS  %d bytes" % (layer, n))
        if vbad:
            bad_vectors += 1
            print("  vector %d: %d layer(s) FAIL" % (v, vbad))
        elif nref == 0:
            unverified += 1
            print("  vector %d: UNVERIFIED (no golden reference for this vector)" % v)
        elif npass != len(LAYERS):
            bad_vectors += 1
            print("  vector %d: INCOMPLETE only %d/%d layers compared"
                  % (v, npass, len(LAYERS)))
        else:
            print("  vector %d: ALL LAYERS PASS" % v)

    ok = nvec - bad_vectors - unverified
    print("\n=== SUMMARY: %d/%d vectors all-layers exact"
          "%s ===" % (ok, nvec,
                      "" if not unverified else
                      "  (%d vector(s) UNVERIFIED - no golden data)" % unverified))
    return 0 if (bad_vectors == 0 and unverified == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
