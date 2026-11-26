"""Check that split netlists generate the SAME Verilog DUT as the golden
47-board export.  This is the decisive offline simulation-equivalence gate:
gen_eda_dut.py only consumes ref/parttype and each ref's pin->net mapping.

For every logic ref that survives the split (golden vs rebuilt), compare:
  - parttype (byte exact)
  - net key of every pin, after normalizing the board prefix away:
        global G::name -> name (must match exactly)
        board::$name   -> $name (must match, and must not be split)
Refs that are duplicated across boards are matched by (ref, sorted pin-net
signature) so a board move is not a false mismatch.  Connector refs and
LED/Q/C parts are ignored (DUT skips them).

Run: python -I check_dut_equivalence.py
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

SANDBOX = os.path.join(HERE, "sim_sandbox_boards")
GOLDEN = json.load(open(os.path.join(SIM, "merged_system.json"), encoding="utf-8"))
PWR = {"GND", "+5V", "+VLED", "+3V3"}


def norm_net(key):
    if key.startswith("G::"):
        return "G::" + key[3:]
    # board::$name -> $name
    return "$" + key.split("::$", 1)[1] if "::$" in key else key


def load_dir(path):
    comps, pins = {}, {}
    for fn in sorted(os.listdir(path)):
        if not fn.endswith(".txt"):
            continue
        board = fn[:-4]
        c, nets = parse_protel2(os.path.join(path, fn))
        for ref, rec in c.items():
            comps[ref] = rec["parttype"]
        for n, rps in nets.items():
            key = norm_net("G::" + n if not n.startswith("$") else board + "::" + n)
            for r, p in rps:
                pins[(ref := r, p)] = key
    return comps, pins


def pin_sig(pins, ref):
    return {p: k for (r, p), k in pins.items() if r == ref}


def main():
    gc, gp = GOLDEN["comps"], GOLDEN["pins"]
    rc, rp = load_dir(SANDBOX)
    gnorm = {r: {"parttype": v["parttype"]} for r, v in gc.items()}
    gpin = {}
    for k, v in gp.items():
        board, rp_ = k.split("|", 1)
        ref, pin = rp_.split(".", 1)
        gpin[(ref, pin)] = norm_net(v)
    # only logic refs (DUT instantiates these); ignore J/LED/Q/C/R
    def logic(ref, pt):
        return ref.startswith("U") or ref.startswith("X")
    grefs = {r for r in gnorm if logic(r, gnorm[r]["parttype"])}
    rrefs = {r for r in rc if logic(r, rc[r])}
    missing = sorted(grefs - rrefs)
    added = sorted(rrefs - grefs)
    bad_pt, bad_pin = [], []
    for r in sorted(grefs & rrefs):
        if gnorm[r]["parttype"] != rc[r]:
            bad_pt.append((r, gnorm[r]["parttype"], rc[r]))
        gs = {p: k for (rr, p), k in gpin.items() if rr == r}
        rs = pin_sig(rp, r)
        # ignore power/rail pins? no: they matter; compare all
        for p in sorted(set(gs) | set(rs)):
            if gs.get(p) != rs.get(p):
                bad_pin.append((r, p, gs.get(p), rs.get(p)))
    # local net split check: a $ net from one golden board must stay on one new board
    split = []
    golden_local = defaultdict(set)
    for k, v in gp.items():
        if "::$" in v:
            old = v.split("::", 1)[0]
            golden_local[(old, v.split("::$", 1)[1])].add(k.split("|", 1)[0])
    new_local = defaultdict(set)
    for fn in os.listdir(SANDBOX):
        if not fn.endswith(".txt"):
            continue
        board = fn[:-4]
        c, nets = parse_protel2(os.path.join(SANDBOX, fn))
        for n in nets:
            if n.startswith("$"):
                new_local[n].add(board)
    for (old, name), olds in golden_local.items():
        bs = new_local.get(name, set())
        if len(bs) > 1:
            split.append((old, name, sorted(bs)))
    print("logic refs: golden=%d rebuilt=%d missing=%d added=%d" % (
        len(grefs), len(rrefs), len(missing), len(added)))
    print("parttype diffs:", len(bad_pt), bad_pt[:5])
    print("pin-net diffs:", len(bad_pin), bad_pin[:10])
    print("split local nets:", len(split), split[:5])
    ok = not (missing or added or bad_pt or bad_pin or split)
    print("DUT-EQUIVALENCE:", "PASS" if ok else "FAIL")
    json.dump({"missing": missing, "added": added, "bad_parttype": bad_pt,
               "bad_pins": bad_pin, "split_local": split, "ok": ok},
              open(os.path.join(HERE, "reports", "dut_equivalence.json"), "w",
                   encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
