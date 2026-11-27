"""Two-phase split board builder with crash-resumable native deletes.

Phase A: copyBoard (persistent), resolve logic page, write progress file.
Phase B: open the logic page, delete non-members in small native batches,
         save, read back.  A connector crash mid-delete leaves the progress
         file intact, so a later run resumes on the SAME copied board without
         re-copying or losing already-applied deletions.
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
PROJ = "74CNN-BRD"


def run(args, timeout=120):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        return json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        return None


def ejs(win, code, timeout=30):
    d = run(["easyeda", "debug", "exec", "--window", win, "--project", PROJ,
             "--timeout", str(timeout), "--code", code], timeout=timeout + 30)
    return ((d or {}).get("result") or {}).get("value") if d and d.get("ok") else None


def comps(win, page, tries=8):
    """Page-scoped component read via CLI.  Native getAll() crosses page
    boundaries and mixes connector-page parts into the logic page."""
    for _ in range(tries):
        d = run(["easyeda", "sch", "list", "--page", page,
                 "--window", win, "--project", PROJ])
        cs = ((d or {}).get("result") or {}).get("components") or []
        out = [{"d": c.get("designator"), "id": c.get("primitiveId")}
               for c in cs if c.get("designator") and c.get("primitiveId")]
        if out:
            return out
        time.sleep(3)
    return None


def healthy(win):
    d = run(["easyeda", "health"])
    return bool(d and d.get("found", {}).get("raw", {}).get("windows"))


def members_of(board):
    for fn in sorted(os.listdir(PART)):
        if fn.endswith("_final.json"):
            p = json.load(open(os.path.join(PART, fn), encoding="utf-8"))
            for nb in p["new_boards"]:
                if nb["name"] == board:
                    return set(nb["members"])
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("board")
    ap.add_argument("source_board")
    ap.add_argument("--window", required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    win = a.window

    members = members_of(a.board)
    if not members:
        raise SystemExit("no partition for " + a.board)
    pdir = os.path.join(PLANS, a.board)
    os.makedirs(pdir, exist_ok=True)
    prog = os.path.join(pdir, "build_progress.json")
    rp = os.path.join(pdir, "sch_build_result.json")
    if os.path.exists(rp) and not a.force:
        print("already built, skip", flush=True)
        return
    state = json.load(open(prog, encoding="utf-8")) if os.path.exists(prog) else {}

    # ---- Phase A: copy and resolve ----
    if not state.get("newBoardName"):
        nb = ejs(win, "return String(await eda.dmt_Board.copyBoard('%s'));" % a.source_board)
        if not nb or str(nb).startswith("ERR"):
            print("COPY FAIL", nb, file=sys.stderr)
            sys.exit(1)
        state = {"newBoardName": nb, "source": a.source_board,
                 "logicPage": None, "deleteDone": []}
        json.dump(state, open(prog, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("copied ->", nb, flush=True)
        time.sleep(10)

    nb = state["newBoardName"]
    if not state.get("logicPage"):
        sch = None
        for _ in range(15):
            d = run(["easyeda", "board", "list", "--project", PROJ, "--window", win])
            for b in ((d or {}).get("result") or {}).get("boards") or []:
                if b.get("name") == nb:
                    sch = b.get("schematicUuid")
                    break
            if sch:
                break
            time.sleep(3)
        pages = []
        for _ in range(15):
            d = run(["easyeda", "sch", "pages", "--project", PROJ, "--window", win])
            pages = [p for p in ((d or {}).get("result") or {}).get("pages") or []
                     if p.get("parentSchematicUuid") == sch]
            if pages:
                break
            time.sleep(3)
        lp = next((p["uuid"] for p in pages
                   if "conn" not in str(p.get("name", "")).lower()),
                  pages[0]["uuid"] if pages else None)
        if not lp:
            print("PAGE RESOLVE FAIL", file=sys.stderr)
            sys.exit(1)
        state["logicPage"] = lp
        json.dump(state, open(prog, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("logic page", lp, flush=True)

    # ---- Phase B: open page, delete, save, read back ----
    lp = state["logicPage"]
    run(["easyeda", "doc", "open", lp, "--window", win, "--project", PROJ])
    time.sleep(4)
    items = comps(win, lp)
    if not items:
        print("PAGE NOT READY (connector may be down)",
              "health:", run(["easyeda", "health"]), flush=True)
        sys.exit(3)
    present = {c.get("d") for c in items if c.get("d")}
    targets = [c["id"] for c in items if c.get("d") not in members]
    done = set(state.get("deleteDone", []))
    todo = [i for i in targets if i not in done]
    if not todo:
        state["deleteComplete"] = True
    keep_refs = sorted(c["d"] for c in items if c.get("d") in members)
    print("components", len(items), "to delete", len(todo),
          "already done", len(done), "missing members",
          sorted(m for m in members if m not in present)[:10], flush=True)

    BATCH = 3
    if state.get("deleteComplete"):
        print("deletes already complete, skip to save", flush=True)
    else:
        for i in range(0, len(todo), BATCH):
            chunk = todo[i:i + BATCH]
            val = ejs(win, "return String(await eda.sch_PrimitiveComponent.delete(%s));"
                      % json.dumps(chunk))
            if str(val).strip() != "true":
                print("DELETE FAIL at", i, val, "connector", healthy(win),
                      flush=True)
                json.dump(state, open(prog, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                sys.exit(4)
            state["deleteDone"].extend(chunk)
            json.dump(state, open(prog, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            time.sleep(0.4)
        state["deleteComplete"] = True
        json.dump(state, open(prog, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    run(["easyeda", "sch", "save", "--doc", lp, "--window", win, "--project", PROJ])
    time.sleep(2)
    survivors = []
    for attempt in range(4):
        if attempt:
            time.sleep(3)
        # CLI page-scoped read avoids native getAll crossing page boundaries.
        got = run(["easyeda", "sch", "list", "--page", lp,
                   "--window", win, "--project", PROJ])
        cs = ((got or {}).get("result") or {}).get("components") or []
        survivors = [c.get("designator") for c in cs if c.get("designator")]
        if survivors:
            break
    result = {"board": a.board, "source": a.source_board, "newBoardName": nb,
              "logicPage": lp, "expectedKeep": keep_refs,
              "survivors": survivors, "deleteCount": len(state["deleteDone"])}
    if not survivors:
        print("READBACK EMPTY - rejecting", flush=True)
        sys.exit(2)
    extra = sorted(set(survivors) - set(keep_refs))
    missing = sorted(set(keep_refs) - set(survivors))
    if extra or missing:
        print("READBACK MISMATCH extra", extra[:12], "missing", missing[:12],
              "- rejecting", flush=True)
        sys.exit(5)
    json.dump(result, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE", a.board, "survivors", len(survivors), flush=True)


if __name__ == "__main__":
    main()
