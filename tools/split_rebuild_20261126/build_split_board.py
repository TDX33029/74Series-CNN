"""Build one split board by copying a source board and deleting non-members.

Uses only native SDK calls through `debug exec` (copyBoard, component
read/delete).  The CLI `sch prim-delete` and `sch list --include-pins` both
crash this host's connector, so they are deliberately avoided.  Member refs
from the partition file are the schematic designators themselves, so no net
name mapping is required.

Usage:
    python -I build_split_board.py <board> <source_board> <ir_page> <netlist> --window W
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLANS = os.path.join(HERE, "plans")
PART = os.path.join(HERE, "partitions")
PROJECT = "74CNN-BRD"


def run(args, timeout=120):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(args, capture_output=True, env=env, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        return r.returncode, json.loads(out[out.index("{"):out.rindex("}") + 1]), out
    except Exception:
        return r.returncode, None, out


def ejs(a, code, timeout=60):
    rc, d, out = run(["easyeda", "debug", "exec", "--window", a,
                      "--project", PROJECT, "--timeout", str(timeout),
                      "--code", code], timeout=timeout + 30)
    if d and d.get("ok"):
        return (d.get("result") or {}).get("value")
    print("  EJS FAIL rc", rc, out[:240], file=sys.stderr, flush=True)
    return None


def members_of(board):
    for fn in sorted(os.listdir(PART)):
        if not fn.endswith("_final.json"):
            continue
        p = json.load(open(os.path.join(PART, fn), encoding="utf-8"))
        for nb in p["new_boards"]:
            if nb["name"] == board:
                return set(nb["members"])
    return None


READ_COMPONENTS = """return JSON.stringify((await eda.sch_PrimitiveComponent.getAll())
  .filter(c=>c.getState_ComponentType()!=='sheet')
  .map(c=>({d:c.getState_Designator(),id:c.getState_PrimitiveId()})));"""


def read_components(win, page_uuid, tries=8):
    """Read ref->pid via native API on an explicit page.

    debug exec operates on the active document, so we open the target page
    first and retry while the freshly copied page hydrates.
    """
    for _ in range(tries):
        v = ejs(win, READ_COMPONENTS)
        if v:
            try:
                items = json.loads(v)
            except Exception:
                items = None
            if items:
                return items
        time.sleep(3)
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("board")
    ap.add_argument("source_board")
    ap.add_argument("ir_page", help="unused, kept for CLI compat")
    ap.add_argument("netlist", help="unused, kept for CLI compat")
    ap.add_argument("--window", required=True)
    a = ap.parse_args()

    members = members_of(a.board)
    if not members:
        raise SystemExit("no partition for " + a.board)

    newboard = ejs(a.window,
                   "return await eda.dmt_Board.copyBoard('%s')"
                   ".catch(e=>'ERR:'+String(e));" % a.source_board)
    if not newboard or str(newboard).startswith("ERR"):
        print("COPY FAIL", newboard, file=sys.stderr)
        sys.exit(1)
    print("  copied ->", newboard, flush=True)
    time.sleep(4)

    # copyBoard leaves an unpredictable page active, so resolve the logic
    # page explicitly and open it.  `debug exec` needs a settled document
    # (wait a few seconds) before native component calls work.
    rc, data, out = run(["easyeda", "board", "list", "--project", PROJECT,
                         "--window", a.window])
    sch = None
    if data and data.get("ok"):
        for b in (data.get("result", {}).get("boards") or []):
            if b.get("name") == newboard:
                sch = b.get("schematicUuid")
    rc, data, out = run(["easyeda", "sch", "pages", "--project", PROJECT,
                         "--window", a.window])
    pages = [p for p in ((data or {}).get("result") or {}).get("pages") or []
             if p.get("parentSchematicUuid") == sch]
    if not pages:
        print("LOGIC PAGE RESOLVE FAIL", out[:300], file=sys.stderr)
        sys.exit(1)
    # Open only the logic page (name without "conn"), once, then settle.
    logic_page = next((p["uuid"] for p in pages
                       if "conn" not in str(p.get("name", "")).lower()),
                      pages[0]["uuid"])
    run(["easyeda", "doc", "open", logic_page, "--window", a.window, "--project", PROJECT])
    time.sleep(4)
    items = read_components(a.window, logic_page)
    print("  logic page", logic_page, "parts", len(items),
          "all pages", [(p["uuid"][:8], p.get("name")) for p in pages], flush=True)
    if not items:
        print("  EMPTY PAGE READ - aborting", a.board, file=sys.stderr)
        sys.exit(3)

    present = {c.get("d") for c in items if c.get("d")}
    keep_pids = [c["id"] for c in items if c.get("d") in members]
    delete_pids = [c["id"] for c in items if c.get("d") not in members]
    keep_refs = sorted(c["d"] for c in items if c.get("d") in members)
    missing = sorted(m for m in members if m not in present)
    print("  keep", len(keep_pids), "delete", len(delete_pids),
          "members missing on page", missing[:20], flush=True)

    # `return String(await ...)` is the form this host's debug exec resolves
    # reliably; wrapping the call in `.catch()` makes it return false.
    BATCH = 3
    for i in range(0, len(delete_pids), BATCH):
        chunk = delete_pids[i:i + BATCH]
        val = ejs(a.window,
                  "return String(await eda.sch_PrimitiveComponent.delete(%s));"
                  % json.dumps(chunk))
        if str(val).strip() != "true":
            print("  DELETE FAIL batch", i // BATCH + 1, val, file=sys.stderr)
            sys.exit(1)
        time.sleep(0.5)

    ejs(a.window, "return await eda.dmt_Schematic.save?.();")
    run(["easyeda", "sch", "save", "--doc", logic_page, "--window", a.window,
         "--project", PROJECT])
    run(["easyeda", "doc", "reload", logic_page, "--window", a.window,
         "--project", PROJECT])
    time.sleep(3)
    run(["easyeda", "doc", "open", logic_page, "--window", a.window, "--project", PROJECT])
    time.sleep(3)
    survivors = [c["d"] for c in (read_components(a.window, logic_page) or [])]
    result = {
        "board": a.board, "source": a.source_board, "newBoardName": newboard,
        "logicPage": logic_page, "expectedKeep": keep_refs,
        "survivors": survivors, "deleteCount": len(delete_pids),
        "missingMembers": missing,
    }
    rp = os.path.join(PLANS, a.board, "sch_build_result.json")
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    if not survivors:
        print("  READBACK EMPTY - rejecting", a.board, file=sys.stderr)
        sys.exit(2)
    json.dump(result, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("  DONE", a.board, "survivors", len(survivors), "->", rp, flush=True)


if __name__ == "__main__":
    main()
