# -*- coding: utf-8 -*-
"""Audit the 19 64p headers using actual PCB pads where available."""
import json, os, sys
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(ROOT, "merged_system_fresh.json")
POWER_KEYS = ("G::GND", "G::+5V", "G::+VLED")
POWER_NAMES = ("GND", "+5V", "+VLED")

HEADERS = [
    ("B04R_CONV1-%d" % i, "J1") for i in range(1, 12)
] + [
    ("B05A-1_POOL1", "J20401"), ("B06R-2", "J20501"), ("B07A-1_POOL2", "J20601"),
    ("B08A-6_FC1", "J20701"), ("B09A-5_FC2", "J20801"), ("B10A-3_ARGMAX", "J20901"),
    ("B11A-1_BUSFAB", "J21001"), ("B12A-1_HOSTIO", "J21101"),
]


def main():
    m = json.load(open(MODEL, encoding="utf-8"))
    pins, nets = m["pins"], m["nets"]
    pcb = {r["board"]: r for r in json.load(open(os.path.join(ROOT, "connector_pads_fresh.json"),
                                                   encoding="utf-8"))}
    model_idx = {}
    for p, n in pins.items():
        b, rp = p.split("|", 1)
        ref, pin = rp.rsplit(".", 1)
        model_idx[(b, ref.split("__")[-1], pin)] = n
    rows = []
    for board, ref in HEADERS:
        if board in pcb:
            c = next(c for c in pcb[board]["connectors"] if c["designator"] == ref)
            pm = {str(p["n"]): (p["net"] or "") for p in c["pads"]}
        else:
            pm = {p: n for (b, r, p), n in model_idx.items() if b == board and r == ref}
            # map keys back to raw names from model net keys
            pm = {p: (n[3:] if n.startswith("G::") else n.split("::", 1)[-1]) for p, n in pm.items()}
        roles = Counter("power" if n in POWER_NAMES else ("empty" if not n else
                          ("spare" if n.startswith("SPARE") else "signal")) for n in pm.values())
        sig = [(p, n) for p, n in pm.items() if n and n not in POWER_NAMES and not n.startswith("SPARE")]
        no_other = []
        for p, n in sig:
            key = ("G::" + n) if n in POWER_NAMES or not ("::" in n) else n
            others = [pp for pp, nn in pins.items() if nn == key and pp.split("|")[0] != board]
            if not others:
                no_other.append((p, n))
        rows.append({"board": board, "header": ref, "pins": len(pm), "roles": dict(roles),
                     "signals": len(sig), "signals_no_other_board": no_other})
    print("headers", len(rows))
    for r in rows:
        print("%-18s %-8s pins=%-2d roles=%-45s sig=%-2d no-other=%d" % (
            r["board"], r["header"], r["pins"], str(r["roles"]), r["signals"],
            len(r["signals_no_other_board"])))
        if r["signals_no_other_board"]:
            print("   no-other:", r["signals_no_other_board"][:8])
    json.dump(rows, open(os.path.join(ROOT, "header_audit.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
