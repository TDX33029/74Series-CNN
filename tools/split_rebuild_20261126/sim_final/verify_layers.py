"""Verify hardware gate-level dumps against the numpy reference for every vector.

Compares all 6 layers byte-exactly:
  INPUT/C1OUT/P1OUT/C2OUT/P2OUT/FC1OUT (byte arrays) and FC2LOG (10 int32 LE).
Also extracts the hardware classification (argmax of FC2 logits) and the
numpy reference classification, and prints a per-vector table.

Usage: python verify_layers.py [ids ...]      (default 0..15)
       python verify_layers.py --base DIR      (dump root, default: script dir)
       python verify_layers.py --vecdir DIR    (numpy exp dir, default project weights/x28s/vectors)
"""
import os, sys, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))

ap = argparse.ArgumentParser()
ap.add_argument("ids", nargs="*", type=int)
ap.add_argument("--base", default=HERE)
ap.add_argument("--vecdir", default=os.path.join(PROJ, "weights", "x28s", "vectors"))
ap.add_argument("--prefix", default="", help="dump filename prefix, e.g. corr_")
ap.add_argument("--subdir", default="sim_v", help="dump directory template, e.g. corrupt_v")
ap.add_argument("--flat", action="store_true", help="dumps live directly in --base")
a = ap.parse_args()
ids = a.ids or list(range(16))

def rd(path):
    with open(path) as f:
        return [x.strip() for x in f if x.strip()]

def cmp_bytes(d, e):
    A, B = rd(d), rd(e)
    ok = A == B
    return ok, (len(A), len(B)), (next((i for i,(x,y) in enumerate(zip(A,B)) if x!=y), None) if not ok else None)

def cmp_logits(d, e):
    # hardware dump: 40 byte lines LE; numpy exp: 10 int32 hex words
    A, B = rd(d), rd(e)
    if len(A) != 40 or len(B) != 10:
        return False, (len(A), len(B)), None
    a32 = ["".join(A[i:i+4][::-1]) for i in range(0, 40, 4)]
    ok = a32 == B
    return ok, (10, 10), (next((i for i,(x,y) in enumerate(zip(a32,B)) if x!=y), None) if not ok else None)

LAYERS = [("INPUT",  "dump_INPUT_%d.hex",  "img_%d.hex",       False),
          ("Conv1",  "dump_C1OUT_%d.hex",  "exp_c1_%d.hex",    False),
          ("Pool1",  "dump_P1OUT_%d.hex",  "exp_p1_%d.hex",    False),
          ("Conv2",  "dump_C2OUT_%d.hex",  "exp_c2_%d.hex",    False),
          ("Pool2",  "dump_P2OUT_%d.hex",  "exp_p2_%d.hex",    False),
          ("FC1",    "dump_FC1OUT_%d.hex", "exp_fc1_%d.hex",   False),
          ("FC2",    "dump_FC2LOG_%d.hex", "logit_%d.hex",     True)]

def s32(x):
    v = int(x, 16) & 0xFFFFFFFF
    return v - 0x100000000 if (v & 0x80000000) else v


def argmax32(ws):
    # logits are signed int32 (tb_numeric uses $signed comparison)
    return max(range(len(ws)), key=lambda i: s32(ws[i]))

all_ok = True
print("vec | %s | hw_class ref_class | verdict" % " ".join("%s" % n for n,_,_,_ in LAYERS))
print("----+-%s-+--------------------+--------" % "-".join("---" for _ in LAYERS))
for k in ids:
    d = a.base if a.flat else os.path.join(a.base, (a.subdir + "%d") % k)
    row = []
    vok = True
    for name, dfmt, efmt, le in LAYERS:
        dp = os.path.join(d, a.prefix + dfmt % k)
        ep = os.path.join(a.vecdir, efmt % k)
        try:
            ok, sizes, bad = cmp_logits(dp, ep) if le else cmp_bytes(dp, ep)
        except FileNotFoundError as e:
            ok, sizes, bad, sizes = False, ("MISSING", 0), None, None
        row.append("OK" if ok else "FAIL")
        vok &= ok
    # classification from FC2 logits
    dp = os.path.join(d, a.prefix + "dump_FC2LOG_%d.hex" % k)
    ep = os.path.join(a.vecdir, "logit_%d.hex" % k)
    hwc = refc = "?"
    try:
        bb = rd(dp)                       # 40 byte words, little-endian int32
        hw32 = ["".join(bb[i*4:i*4+4][::-1]) for i in range(10)]
        hwc = argmax32(hw32)
        refc = argmax32(rd(ep))
    except Exception:
        pass
    verdict = "PASS" if vok else "FAIL"
    all_ok &= vok
    print("%3d | %s |    %-3s    %-3s     | %s" % (k, " ".join(s.ljust(3) for s in row), hwc, refc, verdict))
print("ALL LAYERS BYTE-EXACT: %s" % all_ok)
sys.exit(0 if all_ok else 1)
