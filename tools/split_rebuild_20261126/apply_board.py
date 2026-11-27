"""Apply one split-rebuild board to EasyEDA via serial `pcb add-component`.

The composition's connectivity block is authoritative: every component carries a
real device/library UUID and every connection maps (ref, pin) -> net name.
`pcb add-component` creates the footprint on the PCB, links it to its schematic
twin by uniqueId, assigns each pad's net and recomputes ratlines -- without
schematic compose, sheet geometry or device-identity hydration.

Strictly one board per invocation, no EDA concurrency:

    python -I apply_board.py <board> [--window W] [--dry-run]

It looks up <plan>/composition.json (patched with real device UUIDs), emits the
explicit component queue to <plan>/add_components.json, then applies it one
component at a time, logging every response and re-reading the board at the end.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PLANS = os.path.join(HERE, "plans")
REPORTS = os.path.join(HERE, "reports")
PROJECT = "74CNN-BRD"

# Grid pitch for the initial component landing (mil).  The user does the final
# board-outline / header placement; these coords merely avoid stacking parts.
GRID_X0, GRID_Y0 = 2400, -1400
PITCH_X, PITCH_Y, COLS = 620, 480, 10


def run(args, timeout=90):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(args, capture_output=True, env=env, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    err = r.stderr.decode("utf-8", errors="replace")
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        data = None
    return r.returncode, data, out, err


def parse_netlist(path):
    """Return {ref: {pin: net}} using the authoritative Protel2 net names."""
    lines = open(path, encoding="utf-8-sig").read().splitlines()
    nets = {}
    i = 0
    while i < len(lines):
        if lines[i].strip() == "(":
            name = lines[i + 1].strip() if i + 1 < len(lines) else ""
            pins = []
            j = i + 2
            while j < len(lines) and lines[j].strip() != ")":
                parts = lines[j].split()
                if len(parts) >= 2 and "-" in parts[0]:
                    ref, pin = parts[0].rsplit("-", 1)
                    pins.append((ref, pin))
                j += 1
            for ref, pin in pins:
                nets.setdefault(ref, {})[pin] = name
            i = j + 1
        else:
            i += 1
    return nets


def build_queue(board):
    """Real device identities from composition; net names from split netlist.

    The composition uses short net-label tokens for schematic wiring, while the
    Protel2 netlist carries the hierarchy-qualified global names that must be
    identical across boards for the backplane simulation to stay connected.
    """
    cp = os.path.join(PLANS, board, "composition.json")
    d = json.load(open(cp, encoding="utf-8"))
    cx = d["connectivity"]
    # Most boards keep the functional suffix; the B04-2 split uses bare names.
    nl = os.path.join(HERE, "split_netlists", board + ".txt")
    if not os.path.exists(nl):
        nl = os.path.join(HERE, "split_netlists", board.split("_")[0] + ".txt")
    if not os.path.exists(nl):
        raise SystemExit("netlist not found: " + nl)
    pin_nets = parse_netlist(nl)
    # The composition normalizes every header designator to J1, while the
    # Protel2 netlists keep generator-specific names (J_B042A, J_B061A, ...).
    # Map by position: the unique 64-pin J ref in the netlist owns J1's nets.
    # The netlist only lists pins that carry a net, so a 64-pin header may show
    # fewer than 64 entries (39-64 observed).  Any J-prefixed ref is a header.
    header_refs = [r for r in pin_nets if r.startswith(("J_", "JB"))]
    if header_refs and "J1" not in pin_nets:
        pin_nets["J1"] = pin_nets[header_refs[0]]
    queue = []
    for i, c in enumerate(cx["components"]):
        dev = c["device"]
        queue.append({
            "ref": c["ref"],
            "library": dev["libraryUuid"],
            "uuid": dev["deviceUuid"],
            "uniqueId": c.get("uniqueId", ""),
            "nets": pin_nets.get(c["ref"], {}),
            "x": GRID_X0 + (i % COLS) * PITCH_X,
            "y": GRID_Y0 - (i // COLS) * PITCH_Y,
        })
    return queue


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("board", help="board name, e.g. B04-2A_CONV1")
    ap.add_argument("--window", default="", help="current EDA window id")
    ap.add_argument("--doc", default="", help="target PCB document UUID (from board new)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    board = a.board

    queue = build_queue(board)
    qpath = os.path.join(PLANS, board, "add_components.json")
    os.makedirs(os.path.dirname(qpath), exist_ok=True)
    json.dump(queue, open(qpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("board", board, "components", len(queue), "pins",
          sum(len(x["nets"]) for x in queue))

    if a.dry_run:
        for c in queue[:5]:
            print(" ", c["ref"], c["uuid"], c["nets"])
        return

    if not a.window or not a.doc:
        print("ERROR: --window and --doc are required for apply", file=sys.stderr)
        sys.exit(2)

    results = []
    failures = []
    for i, c in enumerate(queue, 1):
        nets = json.dumps(c["nets"], ensure_ascii=False, separators=(",", ":"))
        args = ["easyeda", "pcb", "add-component",
                "--library", c["library"], "--uuid", c["uuid"],
                "--x", str(c["x"]), "--y", str(c["y"]),
                "--designator", c["ref"], "--unique-id", c["uniqueId"],
                "--nets", nets,
                "--doc", a.doc, "--window", a.window, "--project", PROJECT]
        # The host connector degrades under high-frequency writes.  Retry a
        # transient dispatch failure once; pace every call; checkpoint-save
        # periodically so a crash never loses a whole board.
        rc, data, out, err = run(args)
        if (data is None or data.get("ok") is not True) and "disconnect" in (out + err):
            time.sleep(2.0)
            rc, data, out, err = run(args)
        ok = data is not None and data.get("ok") is True
        rec = {"i": i, "ref": c["ref"], "ok": ok,
               "result": (data or {}).get("result"), "rc": rc,
               "out": out[:2000], "err": err[:1000]}
        results.append(rec)
        if not ok:
            failures.append(rec)
            print("FAIL", i, c["ref"], out[:400], file=sys.stderr)
            # No silent skip: one failed component invalidates the board.
            break
        if i % 10 == 0 or i == len(queue):
            run(["easyeda", "pcb", "save", "--doc", a.doc,
                 "--window", a.window, "--project", PROJECT])
            print("  applied", i, "/", len(queue), flush=True)
            time.sleep(0.8)
        time.sleep(0.35)

    # Authoritative readback: save -> reload -> list.
    rc, data, out, err = run(["easyeda", "pcb", "save",
                              "--doc", a.doc, "--window", a.window,
                              "--project", PROJECT])
    save_ok = data is not None and data.get("ok") is True
    rc2, data2, out2, err2 = run(["easyeda", "doc", "reload",
                                  "--doc", a.doc, "--window", a.window,
                                  "--project", PROJECT])
    reload_ok = data2 is not None and data2.get("ok") is True
    rc3, data3, out3, err3 = run(["easyeda", "pcb", "list",
                                  "--doc", a.doc, "--window", a.window,
                                  "--project", PROJECT])
    listed = ((data3 or {}).get("result") or {}).get("components", []) if data3 else []
    report = {
        "board": board,
        "expected": len(queue),
        "applied": sum(1 for r in results if r["ok"]),
        "failed": len(failures),
        "saveOk": save_ok,
        "reloadOk": reload_ok,
        "listed": len(listed),
        "readbackRefs": [x.get("designator") for x in listed],
        "results": results,
    }
    rp = os.path.join(REPORTS, "apply_%s.json" % board)
    os.makedirs(REPORTS, exist_ok=True)
    json.dump(report, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("RESULT", board, "applied", report["applied"], "failed", report["failed"],
          "listed", report["listed"], "->", rp)
    if failures or not save_ok or not reload_ok or report["listed"] != len(queue):
        sys.exit(1)


if __name__ == "__main__":
    main()
