# -*- coding: utf-8 -*-
"""Merge the strict Simulation3/B04..B10 Protel2 exports into one board-qualified model.

Rules (same as the previous 47-board joint sim):
- global net names merge across boards;
- page-local names ($...) stay board-local;
- AUTO_* names are treated as page-local **only if** the same name occurs on
  more than one board with different pin sets (they are the new renderer's
  replacement for the old $ auto names).
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
MODULES = ["B04", "B05", "B06", "B07", "B08", "B09", "B10"]


def parse_protel2(path):
    text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    lines = text.split("\n")
    comps, nets = {}, {}
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            # A component record may be wrapped in a DOUBLED "[" ... "]" pair:
            #     [
            #     [
            #     DESIGNATOR
            #     U5028
            #     ...
            #     ]
            #     ]
            # The schematic exporter emits a single pair, the PCB exporter
            # doubles it.  Counting both as nesting hid every field of such a
            # record, which silently dropped U5028 from the fromPCB export of
            # B05A_POOL1_b4 while its nets stayed intact (2026-12-11).
            # So: absorb the doubled opening, then read key/value pairs until
            # the matching closing pair.
            rec = {}
            j = i + 1
            opens = 1
            while j < n and lines[j].strip() == "[":
                opens += 1
                j += 1
            closes = 0
            while j < n:
                t = lines[j].strip()
                if t == "]":
                    closes += 1
                    j += 1
                    if closes == opens:
                        break
                    continue
                if t == "[":
                    j += 1
                    continue
                key = t
                val = lines[j + 1].strip() if j + 1 < n else ""
                if key in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT") and key not in rec:
                    rec[key] = val
                j += 2
            ref = rec.get("DESIGNATOR", "")
            if ref:
                comps[ref] = {"parttype": rec.get("PARTTYPE", ""),
                              "footprint": rec.get("FOOTPRINT", "")}
            i = j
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


def netlist_path(module, board):
    d = os.path.join(HERE, module)
    patched = os.path.join(d, board + ".PATCHED.net")
    return patched if os.path.exists(patched) else os.path.join(d, board + ".net")


def main():
    files = []
    for m in MODULES:
        d = os.path.join(HERE, m)
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".net") and not fn.endswith(".raw.net") and not fn.endswith(".PATCHED.net"):
                board = fn[:-4]
                files.append((m, board, netlist_path(m, board)))
    if len(files) != 57:
        raise SystemExit("expected 57 boards, found %d" % len(files))

    parsed = []
    auto_boards = defaultdict(set)
    for module, board, path in files:
        comps, nets = parse_protel2(path)
        parsed.append((module, board, path, comps, nets))
        for name, pins in nets.items():
            if name.startswith("AUTO_"):
                auto_boards[name].add((board, tuple(sorted("%s.%s" % p for p in pins))))

    # AUTO_ names that are identical (same board set + same pin shape) across
    # boards are still local by construction; only names shared by >1 board
    # could be cross-connected. Treat all AUTO_ as board-local to be safe:
    # the new renderer uses them exactly where the old flow used $.
    local_prefixes = ("$", "AUTO_")

    comps, nets, pin_net = {}, {}, {}
    dup_refs = set()
    for module, board, path, bc, bn in parsed:
        for ref, rec in bc.items():
            key = "%s|%s" % (board, ref)
            if key in comps:
                raise SystemExit("duplicate qualified ref %s" % key)
            comps[key] = dict(rec, board=board, module=module, ref=ref)
        for ref in bc:
            pass
        for name, pins in bn.items():
            key = ("%s::%s" % (board, name)) if name.startswith(local_prefixes) else ("G::" + name)
            for r, p in pins:
                q = "%s|%s.%s" % (board, r, p)
                if q in pin_net and pin_net[q] != key:
                    raise SystemExit("pin on two nets: %s %s %s" % (q, pin_net[q], key))
                pin_net[q] = key
                nets.setdefault(key, set()).add(q)

    # duplicate bare refs across boards (expected for J1..J4, R/LED numbering)
    bare = Counter(k.split("|", 1)[1] for k in comps)
    dup_refs = sorted(r for r, c in bare.items() if c > 1)

    missing_pt = sorted(k for k, v in comps.items() if not v["parttype"])
    out = {
        "meta": {"source": "Simulation3 strict EDA export", "boards": len(files),
                 "modules": MODULES},
        "comps": comps,
        "dup_refs": dup_refs,
        "pins": {q: k for q, k in sorted(pin_net.items())},
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
    }
    path = os.path.join(HERE, "merged_b04_b10.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("boards %d  comps %d  dup_refs %d  nets %d  pins %d  missing_parttype %d" %
          (len(files), len(comps), len(dup_refs), len(nets), len(pin_net), len(missing_pt)))
    print("global nets %d  local nets %d" % (sum(1 for k in nets if k.startswith("G::")),
                                              sum(1 for k in nets if not k.startswith("G::"))))
    print("auto names on >1 board: %d" % sum(1 for n, s in auto_boards.items() if len(s) > 1))
    if missing_pt:
        print("missing parttype sample:", missing_pt[:10])
    return 0


if __name__ == "__main__":
    sys.exit(main())
