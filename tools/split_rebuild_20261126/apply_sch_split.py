"""Apply one split board by deleting unwanted parts from a copied source board.

The copied board already has the correct two-page structure (logic + connector)
and inherited device identities/net names.  We only delete the parts on the
logic page that do not belong to this split board.  prim-delete does not need
device identity hydration, so it avoids the host's getProjectFile timeout.

Usage:
    python -I apply_sch_split.py <board> <page_uuid> [--window W] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = "74CNN-BRD"


def run(args, timeout=90):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(args, capture_output=True, env=env, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        data = None
    return r.returncode, data, out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("board")
    ap.add_argument("page")
    ap.add_argument("--window", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--batch", type=int, default=10)
    a = ap.parse_args()

    plan = json.load(open(os.path.join(HERE, "plans", a.board, "sch_delete.json"),
                          encoding="utf-8"))
    refs2pid = json.load(open(os.path.join(HERE, "plans", a.board, "copy_ref2pid.json"),
                              encoding="utf-8"))
    to_delete = [(r, refs2pid[r]) for r in plan["delete"] if r in refs2pid]
    print("board", a.board, "delete", len(to_delete), "of", len(plan["delete"]),
          "missing pid", len(plan["delete"]) - len(to_delete))
    if a.dry_run:
        for r, p in to_delete[:12]:
            print(" ", r, p)
        return

    for i in range(0, len(to_delete), a.batch):
        chunk = to_delete[i:i + a.batch]
        ids = ",".join(p for _, p in chunk)
        rc, data, out = run(["easyeda", "sch", "prim-delete", "--ids", ids,
                             "--doc", a.page, "--window", a.window,
                             "--project", PROJECT])
        ok = data is not None and data.get("ok") is True
        print("batch", i // a.batch + 1, "refs", [r for r, _ in chunk], "ok", ok,
              flush=True)
        if not ok:
            print("FAILED:", out[:400], file=sys.stderr)
            sys.exit(1)
        time.sleep(1.0)

    # read back the survivors
    rc, data, out = run(["easyeda", "sch", "list", "--page", a.page,
                         "--window", a.window, "--project", PROJECT])
    survivors = []
    if data and data.get("ok"):
        survivors = [c.get("designator") for c in
                     (data.get("result", {}).get("components") or []) if c.get("designator")]
    expected = set(plan["keep"])
    actual = set(survivors)
    print("survivors", len(actual), "expected keep(on page)", len(expected),
          "extra deleted", sorted(expected - actual)[:12])
    json.dump({"survivors": survivors, "expectedKeep": plan["keep"]},
              open(os.path.join(HERE, "plans", a.board, "sch_apply_result.json"), "w",
                   encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
