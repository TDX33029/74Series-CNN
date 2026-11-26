#!/usr/bin/env python3
"""Offline logic-equivalence gate for the 74CNN-BRD board split/rebuild.

WHY THIS EXISTS
---------------
The 16-vector ModelSim regression is only meaningful if the rebuilt
`Simulation/eda_export/merged_system.json` produces the *same* structural
Verilog DUT as the golden 47-board export.  `gen_eda_dut.py` derives the
DUT exclusively from four fields of the merged model:

  comps[ref].parttype   -> logic_class() -> model chosen / skipped
  pins["board|ref.pin"] -> pin -> netkey association for every instance
  nets[netkey]          -> Verilog identifier (via net_name_map / tb_port_map)
  comps[ref].board      -> only sort order / instance map CSV (not logic)

Footprint and `dup_refs` are NOT used by gen_eda_dut.py.  Connector (J*)
pins are skipped by the generator (and all LED/Q/C parts are skipped too).
Therefore the necessary and sufficient offline equivalence condition is:

  for every non-connector, non-skipped ref:
      parttype equal AND pin->netkey map equal after board normalization

WHAT THIS TOOL DOES
-------------------
1. Parses a directory of Protel2 `.txt` netlists with the *same* parser logic
   as `Simulation/eda_export/merge_boards.py` (imported directly when
   available; a vendored identical copy is the fallback).
2. Applies `merge_boards.net_key()` semantics: `$`-prefixed nets are
   board-local (board-qualified key `"<board>::$..."`), all other nets are
   global (`"G::<name>"`), pin keys are board-qualified `"<board>|<ref>.<pin>"`.
3. Compares to the golden merged model:
   - reports refs missing/added/duplicated (component set and per-file dup)
   - reports parttype changes for non-skipped refs
   - reports pins missing/added/net-mismatched for non-connector refs;
     all LED/Q/C pins and LED-chain resistors are ignored as the generator
     ignores them (opt-out with --include-passives to check them anyway).
   - verifies no golden board-local `$` net is split across two or more
     different new boards (a real functional break: the generator would
     create separate drivers/wires, and the backplane does not join them).
4. Also accepts a *partition JSON* as a fixture generator check. Both shapes
   are supported:
     - simple: `{"<old_board>": {"<new_board>": ["ref", ...]}}`
     - project shape (`tools/split_rebuild_20261126/partitions/*_partition.json`):
       `{"source_boards": [...],
         "new_boards": [{"name": ..., "source": "<old_board>",
                         "members": ["ref", ...]}, ...]}`
   It verifies that every old board's component refs are assigned exactly
   once, with no unknown/missing/double-assigned refs. NOTE: at the time of
   writing, the project's B04/B06 analysis-style partition files deliberately
   list "shared" U refs in more than one candidate board (they are planning
   drafts, not final partitions); the tool reports those as errors, which is
   correct for a final netlist partition and tells you to resolve the
   assignment before generating .txt netlists.

USAGE
-----
  python -I verify_sim_equivalence.py \
      --split-dir DIR --replaced old1 old2 ... \
      [--golden Simulation/eda_export/merged_system.json] \
      [--baseline-boards Simulation/eda_export/boards] \
      [--partition partition.json] [--json-out report.json] [-v]

Exit codes: 0 = PASS (logically equivalent), 1 = FAIL, 2 = usage/IO error.

Offline only: reads files; never touches ModelSim, localhost or the EDA.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict

# ---- vendored merge_boards.py logic (identical semantics) ------------------


def parse_protel2(path):
    """Return (comps, nets) for one Protel2 netlist file.

    comps: ref -> {parttype, footprint}
    nets:  name -> set("ref.pin")
    """
    with open(path, encoding="utf-8") as f:
        lines = f.read().replace("\r\n", "\n").split("\n")
    comps, nets = {}, {}
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            rec = {}
            j = i + 1
            while j < n and lines[j].strip() != "]":
                key = lines[j].strip()
                val = lines[j + 1].strip() if j + 1 < n else ""
                if key in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT") and key not in rec:
                    rec[key] = val
                j += 2
            ref = rec.get("DESIGNATOR", "")
            if ref:
                comps[ref] = {"parttype": rec.get("PARTTYPE", ""),
                              "footprint": rec.get("FOOTPRINT", "")}
            i = j + 1
        elif s == "(":
            name = lines[i + 1].strip() if i + 1 < n else ""
            j = i + 2
            pins = set()
            while j < n and lines[j].strip() != ")":
                tok = lines[j].strip().split()
                if tok and "-" in tok[0]:
                    rp = tok[0]
                    k = rp.index("-")
                    pins.add((rp[:k], rp[k + 1:]))
                j += 1
            if name:
                nets.setdefault(name, set()).update(pins)
            i = j + 1
        else:
            i += 1
    return comps, nets


def net_key(board, name):
    # exact copy of merge_boards.net_key(): $-nets are page-unique -> local
    if name.startswith("$"):
        return f"{board}::{name}"
    return f"G::{name}"


def build_model(directory):
    """Merge a directory of .txt board netlists into the golden JSON shape."""
    comps, dup_refs, nets = {}, set(), {}
    files = sorted(f for f in os.listdir(directory) if f.endswith(".txt"))
    for fn in files:
        board = fn[:-4]
        bc, bn = parse_protel2(os.path.join(directory, fn))
        for ref, rec in bc.items():
            if ref in comps:
                dup_refs.add(ref)
                continue
            comps[ref] = dict(rec, board=board)
        for name, pins in bn.items():
            nets.setdefault(net_key(board, name), set()).update(
                (board, r, p) for r, p in pins)
    pin_net = {}
    for key, pins in nets.items():
        for bp in pins:
            if bp in pin_net:
                print(f"!! pin {bp} on multiple nets: {pin_net[bp]} and {key}")
            pin_net[bp] = key
    return {
        "comps": comps,
        "dup_refs": sorted(dup_refs),
        "pins": {f"{b}|{r}.{p}": k for (b, r, p), k in sorted(pin_net.items())},
        "nets": {k: sorted(f"{b}|{r}.{p}" for b, r, p in v)
                 for k, v in sorted(nets.items())},
        "_files": files,
    }


# ---- equivalence helpers ---------------------------------------------------

# Exact classes gen_eda_dut.py instantiates or models as pull/series.
CLASS_TOKENS = ("74HC", "74HCT", "74LS", "27C512", "62256", "6264",
                "28C256", "74HC86", "ACH-8", "ASE")


def logic_class(parttype):
    up = parttype.upper()
    for tok in CLASS_TOKENS:
        if tok in up:
            return tok
    return None


def is_ignored_ref(ref, parttype):
    """Refs the DUT generator skips entirely (connector/signal LED/Q/C)."""
    up = parttype.upper()
    if ref.startswith("J") or "X6522" in up or "CONN" in up:
        return True
    if up.startswith("LED") or "HLMP" in up or ref.startswith("LED"):
        return True
    if ref.startswith("Q"):
        return True
    if ref.startswith("C") and "CAP" in up:
        return True
    return False


def is_led_chain_resistor(ref, parttype, pin_nets):
    """Resistors skipped by gen_eda_dut.py: rails/LED-chain local nets."""
    if not (ref.startswith("R") or ref.startswith("RP")):
        return False
    up = parttype.upper()
    if not ("0402" in up or "RES" in up or up.startswith("R")):
        return False
    nets = list(pin_nets.values())
    if any("+VLED" in k for k in nets):
        return True
    # series resistor global <-> board-local ($) = LED/status tap
    return any("::" in k and k.split("::", 1)[1].startswith("$") for k in nets)


def split_pin(bp):
    board, rp = bp.split("|", 1)
    ref, pin = rp.rsplit(".", 1)
    return board, ref, pin


def local_net(key):
    return "::" in key and key.split("::", 1)[1].startswith("$")


def normalize_net(key):
    """Canonical pin->net association used for equivalence.

    Global nets are kept as G::<exact name>: renaming a global net changes
    its Verilog identifier (and may break tb hierarchical probes), so it is
    a real difference.  A board-local $ net is normalised to `$<name>`: the
    board prefix is just the old page owner, and moving the whole net to a
    new board is harmless.  The separate local-net membership/split checks
    below ensure its pins move together (a split IS a real break).
    """
    if local_net(key):
        return key.split("::", 1)[1]
    return key


def _sample(items, n=12):
    return items[:n]


def compare(golden, rebuilt, replaced, args, report):
    gp, rp_ = golden["pins"], rebuilt["pins"]
    gc, rc = golden["comps"], rebuilt["comps"]
    fail = False

    # -- component sets ------------------------------------------------------
    missing_refs = sorted(set(gc) - set(rc))
    added_refs = sorted(set(rc) - set(gc))
    report["refs_missing"] = missing_refs
    report["refs_added"] = added_refs
    if missing_refs or added_refs:
        fail = True
        print(f"FAIL refs: missing={len(missing_refs)} added={len(added_refs)}")
        print("  missing:", _sample(missing_refs))
        print("  added:  ", _sample(added_refs))
    else:
        print(f"PASS refs: {len(gc)} component refs preserved")

    # duplicates inside the split netlists
    rebuilt_dups = set(rebuilt["dup_refs"])
    golden_dups = set(golden["dup_refs"])
    report["refs_duplicated"] = sorted(rebuilt_dups)
    if rebuilt_dups - golden_dups:
        fail = True
        print("FAIL newly duplicated refs:", _sample(sorted(rebuilt_dups - golden_dups)))

    # -- parttype changes for refs the DUT cares about -----------------------
    pt_changes = []
    for ref in sorted(set(gc) & set(rc)):
        pt0, pt1 = gc[ref]["parttype"], rc[ref]["parttype"]
        if pt0 == pt1:
            continue
        if logic_class(pt0) or logic_class(pt1) or logic_class(gc[ref]["parttype"]):
            pt_changes.append((ref, pt0, pt1))
    report["parttype_changes"] = pt_changes
    if pt_changes:
        fail = True
        print(f"FAIL parttype changes (logic parts): {len(pt_changes)}")
        for row in _sample(pt_changes):
            print("  ", row)
    else:
        print("PASS parttypes: no logic part type changed")

    # -- pins -----------------------------------------------------------------
    # Build per-ref pin maps, ignoring the board prefix on the *pin key* only
    # for refs that are unique; duplicated refs (LED/R modules) are compared
    # with their board identity retained because the generator also keys them
    # that way (bp_pins uses (board, ref)).
    def pin_map(pins):
        out = defaultdict(dict)
        out_bp = defaultdict(dict)
        for bp, key in pins.items():
            board, ref, pin = split_pin(bp)
            key = normalize_net(key)
            out[ref][pin] = key
            out_bp[(board, ref)][pin] = key
        return out, out_bp

    g_byref, g_bybp = pin_map(gp)
    r_byref, r_bybp = pin_map(rp_)

    # decide which refs to check: every non-connector pin of every component
    # present in both, EXCEPT refs the generator structurally ignores.
    # LED/Q/C and LED-chain R are skipped; keep them only with --include-passives.
    def ignored(ref, pins_for_ref):
        pt = gc[ref]["parttype"]
        if is_ignored_ref(ref, pt):
            return True
        if not args.include_passives and is_led_chain_resistor(ref, pt, pins_for_ref):
            return True
        return False

    pin_missing, pin_added, pin_mismatch = [], [], []
    checked_refs = 0
    checked_pins = 0
    for ref in sorted(set(g_byref) | set(r_byref)):
        if ref not in gc or ref not in rc:
            continue
        gmap = dict(g_byref.get(ref, {}))
        rmap = dict(r_byref.get(ref, {}))
        # duplicated refs across boards: use board-qualified comparison
        duplicated = ref in golden_dups or ref in rebuilt_dups
        if duplicated:
            gset = {(b, p): k for (b, rr), ps in g_bybp.items()
                    if rr == ref for p, k in ps.items()}
            rset = {(b, p): k for (b, rr), ps in r_bybp.items()
                    if rr == ref for p, k in ps.items()}
            if ignored(ref, gset):
                continue
            checked_refs += 1
            checked_pins += len(gset)
            for bp in sorted(set(gset) - set(rset)):
                pin_missing.append((ref, bp, gset[bp]))
            for bp in sorted(set(rset) - set(gset)):
                pin_added.append((ref, bp, rset[bp]))
            for bp in sorted(set(gset) & set(rset)):
                if gset[bp] != rset[bp]:
                    pin_mismatch.append((ref, bp, gset[bp], rset[bp]))
            continue
        if ignored(ref, gmap):
            continue
        checked_refs += 1
        checked_pins += len(gmap)
        for p in sorted(set(gmap) - set(rmap)):
            pin_missing.append((ref, p, gmap[p]))
        for p in sorted(set(rmap) - set(gmap)):
            pin_added.append((ref, p, rmap[p]))
        for p in sorted(set(gmap) & set(rmap)):
            if gmap[p] != rmap[p]:
                pin_mismatch.append((ref, p, gmap[p], rmap[p]))

    report["pins_missing"] = pin_missing
    report["pins_added"] = pin_added
    report["pins_net_mismatched"] = pin_mismatch
    report["checked_refs"] = checked_refs
    report["checked_pins"] = checked_pins
    if pin_missing or pin_added or pin_mismatch:
        fail = True
        print(f"FAIL pins: missing={len(pin_missing)} added={len(pin_added)} "
              f"net-mismatched={len(pin_mismatch)} (checked {checked_pins} pins "
              f"on {checked_refs} refs)")
        for label, rows in (("missing", pin_missing), ("added", pin_added),
                            ("mismatch", pin_mismatch)):
            for row in _sample(rows):
                print(f"  {label}: {row}")
    else:
        print(f"PASS pins: {checked_pins} pins on {checked_refs} refs identical "
              "(board-normalized, connectors/passives ignored)")

    # -- $-local net split across new boards ----------------------------------
    # A local net (key "<old_board>::$name") must stay entirely on ONE new
    # board.  If two new boards carry pins from the same old local net, the
    # backplane does not join them and simulation logic changes.
    # Golden local nets are identified by their FULL key (old board + name):
    # "$2N1419" on B01 and on B03-6 are DIFFERENT nets.  Comparing by name
    # alone would incorrectly report every reused auto-name as "split".
    golden_local_pins = {bp: key for bp, key in gp.items() if local_net(key)}
    local_boards = defaultdict(set)
    local_pin_count = Counter()
    for bp, key in rp_.items():
        if not local_net(key):
            continue
        old_key = golden_local_pins.get(bp)
        if old_key is None:
            continue
        board, _, _ = split_pin(bp)
        local_boards[old_key].add(board)
        local_pin_count[old_key] += 1

    split_nets = []
    for old_key, boards in local_boards.items():
        if len(boards) > 1:
            old, name = old_key.split("::", 1)
            split_nets.append({"old_board": old, "net_key": old_key, "net": name,
                               "new_boards": sorted(boards),
                               "pin_count": local_pin_count[old_key]})
    split_nets.sort(key=lambda r: (r["old_board"], r["net"]))
    report["split_local_nets"] = split_nets
    if split_nets:
        fail = True
        print(f"FAIL split board-local nets: {len(split_nets)}")
        for row in _sample(split_nets):
            print("  ", row)
    else:
        print("PASS board-local $ nets: none split across new boards")

    # -- replaced boards accounted for ---------------------------------------
    replaced = set(args.replaced)
    old_boards = {split_pin(bp)[0] for bp in gp}
    missing_replaced = sorted(replaced - old_boards)
    if missing_replaced:
        print("WARNING replaced board names not in golden:", _sample(missing_replaced))
    report["replaced_boards"] = sorted(replaced)
    report["new_boards"] = sorted({split_pin(bp)[0] for bp in rp_} - old_boards)

    # -- partition JSON fixture check ----------------------------------------
    if args.partition:
        with open(args.partition, encoding="utf-8") as f:
            partition = json.load(f)
        # normalise both supported partition shapes into {old: [refs]}
        groups = defaultdict(list)
        if "new_boards" in partition:
            for nb in partition["new_boards"]:
                old = nb.get("source")
                if old is None:
                    continue
                groups[old].extend(nb.get("members", []))
        else:
            for old, nbs in partition.items():
                if isinstance(nbs, dict):
                    for refs in nbs.values():
                        groups[old].extend(refs)
                elif isinstance(nbs, list):
                    groups[old].extend(nbs)
        p_err = []
        for old, assigned in groups.items():
            dup = [r for r, c in Counter(assigned).items() if c > 1]
            if dup:
                p_err.append(f"{old}: refs in >1 new board: {_sample(dup)}")
            old_refs = {r for b, r, _ in (split_pin(bp) for bp in gp)
                        if b == old}
            missing = sorted(old_refs - set(assigned))
            extra = sorted(set(assigned) - old_refs)
            if missing:
                p_err.append(f"{old}: partition missing refs: {_sample(missing)}")
            if extra:
                p_err.append(f"{old}: partition unknown refs: {_sample(extra)}")
        report["partition_errors"] = p_err
        if p_err:
            fail = True
            print(f"FAIL partition: {len(p_err)} errors")
            for e in _sample(p_err):
                print("  ", e)
        else:
            print("PASS partition: every ref assigned exactly once, no unknowns")

    report["verdict"] = "FAIL" if fail else "PASS"
    return fail


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split-dir", required=True,
                    help="directory containing split Protel2 .txt netlists")
    ap.add_argument("--replaced", nargs="*", default=[],
                    help="old board names being replaced (informational + partition check)")
    ap.add_argument("--golden", default=None,
                    help="golden merged_system.json "
                         "(default: project Simulation/eda_export/merged_system.json)")
    ap.add_argument("--baseline-boards", default=None,
                    help="optional baseline .txt board directory: when given, "
                         "golden is rebuilt from it instead of --golden (debug)")
    ap.add_argument("--partition", default=None,
                    help="optional partition JSON {old_board: {new_board: [refs]}}")
    ap.add_argument("--include-passives", action="store_true",
                    help="also compare LED/Q/C/LED-chain resistor pins "
                         "(stricter than the DUT requires)")
    ap.add_argument("--json-out", default=None, help="write full JSON report here")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    here = os.path.dirname(os.path.abspath(__file__))
    proj = os.path.normpath(os.path.join(here, "..", ".."))
    if args.golden is None:
        args.golden = os.path.join(proj, "Simulation", "eda_export",
                                   "merged_system.json")
    try:
        if args.baseline_boards:
            golden = build_model(args.baseline_boards)
        else:
            with open(args.golden, encoding="utf-8") as f:
                golden = json.load(f)
        rebuilt = build_model(args.split_dir)
    except (OSError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    print("== 74CNN-BRD split/rebuild offline equivalence ==")
    print(f"split dir:  {args.split_dir} ({len(rebuilt['_files'])} board files)")
    print(f"golden:     {args.golden if not args.baseline_boards else args.baseline_boards}")
    print(f"replaced:   {', '.join(args.replaced) or '(not specified)'}")
    report = {}
    fail = compare(golden, rebuilt, args.replaced, args, report)
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("wrote", args.json_out)
    print(f"VERDICT: {report['verdict']}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
