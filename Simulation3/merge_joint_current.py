# -*- coding: utf-8 -*-
"""Build the current 73-board joint model from the POST-REPAIR netlist set.

This deliberately does NOT use netlist_path(), because netlist_path() prefers
*.PATCHED.net and the old B05-4 patch is stale after the schematic repair.

Board set:
  old B01/B02/B03-1..8 and B13 (schematic unchanged this round)
  new B04R_CONV1-1..11
  new B05A/B06A/B07A/B08A/B09A/B10A, B11A, B12A
  (B11/B12 use the 2026-12-01 04:47 re-exports, not the old B11/B12)

Rules:
  - non-$/AUTO nets are global and merge by name;
  - $/AUTO nets are board-local;
  - component/pin key is board|ref.pin.
"""
import csv
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from merge_export import parse_protel2

NEW_MODULES = ["B04", "B05", "B06", "B07", "B08", "B09", "B10", "B11", "B12"]
OLD_BOARDS = [
    "B01_SUPERVISOR", "B02_TIMING",
    *[f"B03-{i}_MEMORY" for i in range(1, 9)],
    "B13_LUT_REF",
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect():
    files = []
    for module in NEW_MODULES:
        d = os.path.join(HERE, module)
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".net"):
                continue
            if fn.endswith(".raw.net") or fn.endswith(".PATCHED.net"):
                continue
            board = fn[:-4]
            files.append((module, board, os.path.join(d, fn), "auto"))
    for board in OLD_BOARDS:
        path = os.path.join(HERE, "original_74CNN-BRD", board + ".net")
        files.append((board.split("_")[0].split("-")[0], board, path, "old_unchanged"))
    # 2026-12-01 03:50 is the start of the post-repair re-export window
    # (B05-4 04:00:05 ... B10-3 04:10:14, then B11/B12 04:47-04:48).
    cutoff = datetime(2026, 12, 1, 3, 50, tzinfo=timezone(timedelta(hours=8))).timestamp()
    fixed = []
    for module, board, path, prov in files:
        if prov == "auto":
            prov = "repaired_reexport" if os.path.getmtime(path) >= cutoff else "old_but_unchanged"
        fixed.append((module, board, path, prov))
    return fixed


def main():
    files = collect()
    boards = [b for _, b, _, _ in files]
    if len(boards) != len(set(boards)):
        raise SystemExit("duplicate board: " + str([b for b, c in Counter(boards).items() if c > 1]))

    comps, nets, pin_net = {}, {}, {}
    manifest = []
    for module, board, path, provenance in files:
        rec = {
            "module": module, "board": board, "file": path,
            "bytes": os.path.getsize(path),
            "mtime": datetime.fromtimestamp(os.path.getmtime(path)).isoformat(timespec="seconds"),
            "sha256": sha256(path), "provenance": provenance,
        }
        manifest.append(rec)
        bc, bn = parse_protel2(path)
        modname = board[:3] if board.startswith(("B01", "B02", "B03", "B13")) else module
        for ref, c in bc.items():
            q = "%s|%s" % (board, ref)
            if q in comps:
                raise SystemExit("duplicate comp %s" % q)
            comps[q] = dict(c, board=board, module=modname, ref=ref)
        for name, pins in bn.items():
            key = ("%s::%s" % (board, name)) if name.startswith(("$", "AUTO_")) else ("G::" + name)
            for r, p in pins:
                q = "%s|%s.%s" % (board, r, p)
                if q in pin_net and pin_net[q] != key:
                    raise SystemExit("pin on two nets: %s %s %s" % (q, pin_net[q], key))
                pin_net[q] = key
                nets.setdefault(key, set()).add(q)

    bare = Counter(k.split("|", 1)[1] for k in comps)
    out = {
        "meta": {
            "source": "Simulation3 current post-repair set",
            "boards": len(files),
            "modules": NEW_MODULES,
            "old_boards": OLD_BOARDS,
            "rule": "global nets merge; $/AUTO_ board-local; key board|ref.pin",
            "manifest": manifest,
        },
        "comps": comps,
        "dup_refs": sorted(r for r, c in bare.items() if c > 1),
        "pins": {q: k for q, k in sorted(pin_net.items())},
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
    }
    path = os.path.join(HERE, "merged_joint_current.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    with open(os.path.join(HERE, "current_netlist_manifest.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["module", "board", "file", "bytes", "mtime", "sha256", "provenance"])
        w.writeheader()
        w.writerows(manifest)

    print("boards %d comps %d nets %d pins %d missing_pt %d dup_refs %d" % (
        len(files), len(comps), len(nets), len(pin_net),
        sum(1 for v in comps.values() if not v["parttype"]), len(out["dup_refs"])))
    print("global nets", sum(1 for k in nets if k.startswith("G::")),
          "local nets", sum(1 for k in nets if not k.startswith("G::")))
    print("manifest", os.path.join(HERE, "current_netlist_manifest.csv"))
    print("model   ", path)


if __name__ == "__main__":
    main()
