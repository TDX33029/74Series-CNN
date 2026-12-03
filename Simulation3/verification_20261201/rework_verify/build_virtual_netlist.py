# -*- coding: utf-8 -*-
"""Step 6a: build the *virtual post-rework* netlist model.

Two models are produced:
  A. name-merged model (all 57 boards, global-name merge, like Simulation3/
     merge_export.py) -- this is what the existing DUT generator consumes;
  B. a per-board connector-aware model for the 7 reworked boards, used to
     prove the nine nets now reach the 64p header.

The rework is applied as *net renames only* (no connector pin moves change
net names): a connector move keeps every pin's net; it only changes the
physical mate.  So for boards B05A-1/B07A-1/B08A-1/B09A-12/B10A-1 the virtual
netlist is byte-identical to the current one.  Only B10A-1 (J4.50/51),
B10A-2 (J2.50/51 + J3.50..58) and B10A-3 (J1.50..58) get edits.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SIM3 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, SIM3)
from merge_export import parse_protel2, netlist_path

PRJ = os.path.dirname(os.path.dirname(SIM3))
OUT = HERE
MODULES = ["B04", "B05", "B06", "B07", "B08", "B09", "B10"]

NINE = [(50, "RESET_N"), (51, "ARGMAX_DONE"), (52, "ARGMAX_BUSY_N"),
        (53, "SCORE_RD"), (54, "SCORE_ADDR3"), (55, "SCORE_ADDR4"),
        (56, "SCORE_ADDR5"), (57, "RESULT_IN2"), (58, "RESULT_IN3")]

# Virtual rework edits: (board, ref, pin) -> new net name
EDITS = {}
for p, net in NINE:
    EDITS[("B10A-2_ARGMAX", "J3", p)] = net
    EDITS[("B10A-3_ARGMAX", "J1", p)] = net
EDITS[("B10A-1_ARGMAX", "J4", 50)] = "RESULT_IN2"
EDITS[("B10A-1_ARGMAX", "J4", 51)] = "RESULT_IN3"
EDITS[("B10A-2_ARGMAX", "J2", 50)] = "RESULT_IN2"
EDITS[("B10A-2_ARGMAX", "J2", 51)] = "RESULT_IN3"

def boards():
    for m in MODULES:
        d = os.path.join(SIM3, m)
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".net") and not fn.endswith(".raw.net") \
               and not fn.endswith(".PATCHED.net"):
                yield m, fn[:-4]

def main():
    parsed = []
    for m, b in boards():
        c, n = parse_protel2(netlist_path(m, b))
        parsed.append((m, b, c, n))

    # ---- model B: per-board, connector-aware -------------------------------
    post = {}
    nedit = 0
    for m, b, c, n in parsed:
        p2n = {}
        for net, pins in n.items():
            for r, p in pins:
                p2n[(r, p)] = net
        changed = []
        for (eb, er, ep), net in EDITS.items():
            if eb != b:
                continue
            old = p2n.get((er, str(ep)))
            if old == net:
                continue
            p2n[(er, str(ep))] = net
            changed.append({"ref": er, "pin": ep, "old": old, "new": net})
            nedit += 1
        # rebuild nets from pins (a pin moved out of a SPARE group)
        nets = {}
        for (r, p), net in p2n.items():
            nets.setdefault(net, set()).add((r, p))
        post[b] = {"module": m, "comps": c, "nets": nets, "edits": changed}

    # ---- model A: global merge over the virtual boards ---------------------
    pin_net = {}
    gnets = {}
    comps = {}
    prefix = ("$", "AUTO_")
    for m, b, c, n in parsed:
        sets = post[b]["nets"]
        for r, rec in c.items():
            comps["%s|%s" % (b, r)] = dict(rec, board=b, module=m, ref=r)
        for net, pins in sets.items():
            key = ("%s::%s" % (b, net)) if net.startswith(prefix) else ("G::" + net)
            for r, p in pins:
                q = "%s|%s.%s" % (b, r, p)
                if q in pin_net and pin_net[q] != key:
                    raise SystemExit("pin on two nets: %s" % q)
                pin_net[q] = key
                gnets.setdefault(key, set()).add(q)

    merged = {"meta": {"source": "virtual post-rework", "boards": len(parsed)},
              "comps": comps,
              "nets": {k: sorted(v) for k, v in sorted(gnets.items())},
              "pins": {q: k for q, k in sorted(pin_net.items())}}
    with open(os.path.join(OUT, "VIRTUAL_merged_system.json"), "w",
              encoding="utf-8", newline="\n") as f:
        json.dump(merged, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "VIRTUAL_board_nets.json"), "w",
              encoding="utf-8", newline="\n") as f:
        json.dump({b: {"module": d["module"],
                       "nets": {k: sorted(v) for k, v in d["nets"].items()},
                       "edits": d["edits"]} for b, d in post.items()},
                  f, ensure_ascii=False, indent=1)
    print("boards %d  comps %d  nets %d  pins %d  edits %d"
          % (len(parsed), len(comps), len(merged["nets"]), len(pin_net), nedit))
    return 0

if __name__ == "__main__":
    sys.exit(main())
