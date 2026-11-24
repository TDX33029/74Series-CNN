"""Independent verification of B08-2_FC1 2-net cleanup. Usage: python _verify_cleanup.py <before.json> <after.json> [prev_drc.json] [final_drc.json]"""
import json
import hashlib
import sys
from collections import Counter, defaultdict

BASE = "tools/routing_batch/applied/B08-2_FC1/"
RIP_NETS = ["/B08_S09_FC1/FC_BM5", "/B08_S09_FC1/FC_BM8"]
POWER_NETS = ["GND", "+5V", "+VLED"]


def fixed_hash(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def load(p):
    return json.load(open(p, encoding="utf-8"))


def copper_index(d):
    """Return per-net {lines:[canonical...], vias:[canonical...]} and totals."""
    cu = d["copper"]
    lines = defaultdict(list)
    vias = defaultdict(list)
    for x in cu["lines"]:
        lines[x.get("net", "")].append(x)
    for x in cu["vias"]:
        vias[x.get("net", "")].append(x)
    return lines, vias, cu


def canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False)


def net_hash(items):
    return hashlib.sha256("\n".join(sorted(canon(x) for x in items)).encode("utf-8")).hexdigest()[:16]


def main():
    before = load(sys.argv[1] if len(sys.argv) > 1 else BASE + "_before_cleanup.json")
    after = load(sys.argv[2] if len(sys.argv) > 2 else BASE + "_after_ripup_check.json")
    ok = True

    bl, bv, bcu = copper_index(before)
    al, av, acu = copper_index(after)

    print("=== COPPER TOTALS ===")
    print("before: lines=%d vias=%d ; after: lines=%d vias=%d" % (
        len(bcu["lines"]), len(bcu["vias"]), len(acu["lines"]), len(acu["vias"])))
    print("delta: lines=%+d vias=%+d" % (
        len(acu["lines"]) - len(bcu["lines"]), len(acu["vias"]) - len(bcu["vias"])))

    print("=== RIP NETS: must be 0 lines / 0 vias after ===")
    for n in RIP_NETS:
        b = (len(bl.get(n, [])), len(bv.get(n, [])))
        a = (len(al.get(n, [])), len(av.get(n, [])))
        good = a == (0, 0)
        ok &= good
        print("%s before=%s after=%s %s" % (n, b, a, "OK" if good else "FAIL"))

    print("=== ALL OTHER NETS (192): per-net lines/vias hash and count ===")
    other = sorted((set(bl) | set(al)) - set(RIP_NETS) - {""})
    print("other net count:", len(other))
    mism = []
    for n in other:
        binfo = (len(bl.get(n, [])), len(bv.get(n, [])), net_hash(bl.get(n, [])), net_hash(bv.get(n, [])))
        ainfo = (len(al.get(n, [])), len(av.get(n, [])), net_hash(al.get(n, [])), net_hash(av.get(n, [])))
        if binfo != ainfo:
            mism.append((n, binfo, ainfo))
    print("mismatched other nets:", len(mism))
    for n, b, a in mism[:20]:
        print("  MISMATCH", n, b, a)
    ok &= not mism

    # netless copper must also be unchanged
    netless_b = (len(bl.get("", [])), len(bv.get("", [])))
    netless_a = (len(al.get("", [])), len(av.get("", [])))
    print("netless copper before/after:", netless_b, netless_a)
    ok &= netless_b == netless_a

    print("=== FIXED OBJECTS ===")
    for key in ["components", "silk", "outline", "rules"]:
        bh, ah = fixed_hash(before.get(key)), fixed_hash(after.get(key))
        nb = len(before.get(key, [])) if isinstance(before.get(key), list) else "n/a"
        na = len(after.get(key, [])) if isinstance(after.get(key), list) else "n/a"
        same = bh == ah
        ok &= same
        print("%s count %s->%s hash %s %s %s" % (key, nb, na, bh, ah, "MATCH" if same else "MISMATCH"))
    cb, ca = before.get("copperLayers"), after.get("copperLayers")
    same = cb == ca
    ok &= same
    print("copperLayers %s->%s %s" % (cb, ca, "MATCH" if same else "MISMATCH"))

    print("=== DRC (if provided) ===")
    if len(sys.argv) > 4:
        prev = load(sys.argv[3])
        final = load(sys.argv[4])
        def stats(d):
            v = d["violations"]
            sig = [x for x in v if x.get("rule") == "Connection Error" and x.get("net") not in POWER_NETS]
            cl = [x for x in v if x.get("rule") == "Clearance Error"]
            ce = [x for x in v if x.get("rule") == "Connection Error"]
            return {
                "total": d["total"], "counts": d["counts"],
                "signal_unconn": len(sig), "signal_nets": len(set(x["net"] for x in sig)),
                "clearance": len(cl), "all_ce": len(ce),
                "rip_net_ce": sum(1 for x in ce if x.get("net") in RIP_NETS),
                "target_residual": None,
            }
        ps, fs = stats(prev), stats(final)
        print("prev:", json.dumps(ps, ensure_ascii=False, sort_keys=True))
        print("final:", json.dumps(fs, ensure_ascii=False, sort_keys=True))
        print("clearance zero:", fs["clearance"] == 0)
        print("signal unconn delta:", fs["signal_unconn"] - ps["signal_unconn"])
        print("rip-net CE final (should show new breaks):", fs["rip_net_ce"])

    print("=== RESULT ===", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
