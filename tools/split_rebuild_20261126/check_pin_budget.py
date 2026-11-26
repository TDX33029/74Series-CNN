"""Recompute the connector pin budget for each proposed new board, per source.

Refs like LED21011 repeat across source boards, so nets must be matched within
the source board that owns them (board-qualified), never globally by ref alone.

A net needs a connector pin on a new board only if:
  (a) it was a backplane net on the source board's J header, or
  (b) it is cut between new boards derived from the SAME source.

Run: python -I check_pin_budget.py
"""
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SIM = os.path.join(ROOT, "Simulation", "eda_export")
sys.path.insert(0, SIM)
from merge_boards import parse_protel2  # noqa: E402

PART = os.path.join(HERE, "partitions")
PWR = {"GND", "+5V", "+VLED", "+3V3"}
LIMIT = 54


def main():
    for fn in sorted(f for f in os.listdir(PART) if f.endswith("_partition.json")):
        p = json.load(open(os.path.join(PART, fn), encoding="utf-8"))
        newboards = [nb for nb in p["new_boards"]]
        print("=== %s ===" % p["group"])
        for nb in newboards:
            nb["pin_budget"] = 0
            nb["pin_nets"] = []
        # group new boards by source
        bysrc = defaultdict(list)
        for nb in newboards:
            bysrc[nb["source"]].append(nb)
        for src, members in bysrc.items():
            c, nets = parse_protel2(os.path.join(SIM, "boards", src + ".txt"))
            jnets, netrefs = set(), {}
            for n, pins in nets.items():
                if n in PWR:
                    continue
                refs = set(r for r, pp in pins)
                netrefs[n] = refs
                if n.startswith("$"):
                    continue
                if any(r.startswith("J") for r in refs):
                    jnets.add(n)
            # which new boards of THIS source touch each net
            touch = defaultdict(set)
            for idx, nb in enumerate(members):
                mem = set(nb["members"])
                for n, refs in netrefs.items():
                    if refs & mem:
                        touch[n].add(idx)
            for n, idxs in touch.items():
                if n.startswith("$"):
                    continue  # board-local, stays inside its new board
                need = set(idxs)
                if n in jnets:
                    # every board touching a former backplane net needs a pin
                    pass
                if len(idxs) > 1 or n in jnets:
                    for i in need:
                        members[i].setdefault("_pins", set()).add(n)
            for i, nb in enumerate(members):
                pins = sorted(nb.pop("_pins", set()))
                nb["pin_budget"] = len(pins)
                nb["pin_nets"] = pins
                flag = "OVER" if len(pins) > LIMIT else "ok"
                print("  %-18s src=%-16s pins=%3d %s" % (
                    nb["name"], src, len(pins), flag))
        json.dump(p, open(os.path.join(PART, fn), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
