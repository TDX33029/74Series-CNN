# -*- coding: utf-8 -*-
"""Check seam net completeness (connector pin must reach at least one device pin)."""
import json, os, sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    model = json.load(open(os.path.join(ROOT, "merged_system_fresh.json"), encoding="utf-8"))
    ed = json.load(open(os.path.join(ROOT, "connector_edges_fresh.json"), encoding="utf-8"))
    pins, nets = model["pins"], model["nets"]
    bad = []
    seam_net_pins = defaultdict(set)
    for e in ed["edges"]:
        # merged net is the key after union; find by pin key
        up_pin = "%s|%s__%s.%s" % (e["upper"], e["upper"].replace("-", "_"), e["upper_conn"], e["pin"])
        # simpler: resolve by board/ref; ref may already qualified
        # use the stored net key indirectly
        pass
    # Build board+ref+pin -> net
    idx = {}
    for p, n in pins.items():
        b, rp = p.split("|", 1)
        ref, pin = rp.rsplit(".", 1)
        idx[(b, ref, pin)] = n
    for e in ed["edges"]:
        uq = e["upper"].replace("-", "_") + "__" + e["upper_conn"]
        lq = e["lower"].replace("-", "_") + "__" + e["lower_conn"]
        un = idx.get((e["upper"], uq, e["pin"]))
        ln = idx.get((e["lower"], lq, e["pin"]))
        if un is None or ln is None:
            bad.append(("missing pin index", e, un, ln))
            continue
        if un != ln:
            bad.append(("net not unioned", e, un, ln))
        seam_net_pins[un].add((e["upper"], uq, e["pin"]))
        seam_net_pins[un].add((e["lower"], lq, e["pin"]))
    # for each seam net, count non-connector device pins
    open_sig = []
    for net, connpins in seam_net_pins.items():
        if net.startswith("G::") and net in ("G::GND", "G::+5V", "G::+VLED"):
            continue
        if "SPARE" in net:
            continue
        members = nets.get(net, [])
        dev = [p for p in members if not p.split("|", 1)[1].split(".")[0].split("__")[-1].startswith("J")]
        if len(dev) == 0:
            open_sig.append((net, len(members), sorted(connpins)[:4]))
    print("edge pin index/bad", len(bad))
    for b in bad[:10]:
        print(" ", b)
    print("seam nets", len(seam_net_pins), "signal nets with no device pin", len(open_sig))
    for o in open_sig[:20]:
        print(" ", o)
    # duplicate edges
    counter = Counter((e["upper"], e["upper_conn"], e["pin"]) for e in ed["edges"])
    print("duplicate upper pins", [(k, v) for k, v in counter.items() if v > 1][:10])
    return 0


if __name__ == "__main__":
    sys.exit(main())
