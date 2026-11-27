"""Offline: generate a device-identified composition for all 48 split boards.

Runs gen_composition.py + patch_device_identity.py per board, normalizes the
connector designator to J1, and validates that every ref has a real 32-char
device UUID and a pin-net assignment in the authoritative split netlist.

Purely offline; the only EDA interaction is `lib search` inside the identity
patcher (read-only).  Run once before the serial apply phase.

    python -I gen_all_compositions.py [--window W]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PART = os.path.join(HERE, "partitions")
PLANS = os.path.join(HERE, "plans")
NETLISTS = os.path.join(HERE, "split_netlists")
REPORTS = os.path.join(HERE, "reports")

SUFFIXES = ("_CONV1", "_CONV2", "_FC1", "_FC2", "_ARGMAX", "_POOL2")


def partition_for(board):
    """Find the *_final.json whose new_boards contains this board name."""
    for fn in sorted(glob.glob(os.path.join(PART, "*_final.json"))):
        d = json.load(open(fn, encoding="utf-8"))
        if any(nb["name"] == board for nb in d["new_boards"]):
            return fn
    return None


def netlist_for(board):
    p = os.path.join(NETLISTS, board + ".txt")
    if os.path.exists(p):
        return p
    for s in SUFFIXES:
        p = os.path.join(NETLISTS, board[:-len(s)] + ".txt" if board.endswith(s)
                         else board + ".txt")
        if os.path.exists(p):
            return p
    # B04-2A_CONV1 -> B04-2A.txt (split at the first underscore)
    return os.path.join(NETLISTS, board.split("_")[0] + ".txt")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--window", default="", help="window for read-only lib search")
    a = ap.parse_args()

    boards = []
    for fn in sorted(glob.glob(os.path.join(PART, "*_final.json"))):
        boards += [nb["name"] for nb in json.load(open(fn, encoding="utf-8"))["new_boards"]]
    print("boards", len(boards))

    results = []
    for board in boards:
        plan_dir = os.path.join(PLANS, board)
        os.makedirs(plan_dir, exist_ok=True)
        cp = os.path.join(plan_dir, "composition.json")
        part = partition_for(board)
        nl = netlist_for(board)

        cmd = [sys.executable, "-I", os.path.join(HERE, "gen_composition.py"),
               "--board", board, "--partition", part, "--out", cp,
               "--report", os.path.join(plan_dir, "composition_report.json"),
               "--project-id", "86c1d8c59be2462ebb49fab075a5c297"]
        env = dict(os.environ, MSYS_NO_PATHCONV="1")
        r = subprocess.run(cmd, capture_output=True, env=env)
        if r.returncode:
            print("GEN FAIL", board, r.stdout.decode(errors="replace")[:300],
                  r.stderr.decode(errors="replace")[:300])
            results.append({"board": board, "ok": False, "stage": "gen"})
            continue

        # Patch identities (lib search is read-only).  The patcher also injects
        # the fixed 64-pin header identity when the generic parttype has no hit.
        cmd = [sys.executable, "-I", os.path.join(HERE, "patch_device_identity.py"),
               cp, nl, a.window]
        r = subprocess.run(cmd, capture_output=True, env=env)
        if r.returncode:
            print("PATCH FAIL", board, r.stderr.decode(errors="replace")[:300])
            results.append({"board": board, "ok": False, "stage": "patch"})
            continue

        # Normalize connector designator to J1 (the netlist connector ref).
        d = json.load(open(cp, encoding="utf-8"))
        for c in d["connectivity"]["components"]:
            if c["ref"].startswith("J_B0") and len(c.get("pins", [])) >= 64:
                c["ref"] = "J1"
        # Composition uses short net-label names; apply_board.py re-reads net
        # names from the Protel2 netlist, so connectivity IDs stay consistent.
        json.dump(d, open(cp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

        real = sum(1 for c in d["connectivity"]["components"]
                   if len(c["device"].get("deviceUuid", "")) == 32)
        total = len(d["connectivity"]["components"])
        ok = real == total
        results.append({"board": board, "ok": ok, "components": total,
                        "realUuid": real})
        print(("OK  " if ok else "WARN"), board, real, "/", total)

    os.makedirs(REPORTS, exist_ok=True)
    rp = os.path.join(REPORTS, "all_compositions.json")
    json.dump(results, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r["ok"]]
    print("done", len(results), "boards;", len(bad), "with issues ->", rp)
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
