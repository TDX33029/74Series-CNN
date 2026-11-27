"""Serial: create the 48 split-rebuild boards in EDA, one board at a time.

Per the approved delivery boundary this phase creates ONLY the board + one
64-pin backplane header with its frozen power/data net assignments.  Component
placement and routing belong to the later layout phase (after the user has
drawn the board outlines and placed the headers by hand).  Keeping this phase
to a single pcb.add-component per board also avoids the host connector crash
observed when placing hundreds of parts in one session.

For each board:
  1. easyeda board new --project <uuid> --name <display name>
  2. resolve the new PCB document UUID from a fresh doc list
  3. one pcb add-component for the 64-pin header (nets from the split netlist)
  4. save + reload + pcb list readback, recorded in reports/

The pilot board already exists as PCB122 (UUID 59e57ef1bb7a3bde); pass
--reuse-pilot to fill it instead of creating a duplicate.

Usage:
    python -I create_all_boards.py --window W [--reuse-pilot] [--only BOARD]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from apply_board import build_queue  # noqa: E402

REPORTS = os.path.join(HERE, "reports")
PART = os.path.join(HERE, "partitions")
PLANS = os.path.join(HERE, "plans")
PROJECT_UUID = "86c1d8c59be2462ebb49fab075a5c297"
PROJECT = "74CNN-BRD"
PILOT_UUID = "59e57ef1bb7a3bde"


def run(args, timeout=180):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(args, capture_output=True, env=env, timeout=timeout)
    out = r.stdout.decode("utf-8", errors="replace")
    err = r.stderr.decode("utf-8", errors="replace")
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        data = None
    return r.returncode, data, out, err


def doc_list(window):
    rc, data, out, err = run(["easyeda", "doc", "ls",
                              "--window", window, "--project", PROJECT])
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0] in ("pcb", "schematic"):
            rows.append((parts[0], parts[1], parts[2]))
    return rows, out


def _flush(log):
    os.makedirs(REPORTS, exist_ok=True)
    rp = os.path.join(REPORTS, "create_all_boards.json")
    json.dump(log, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return rp


def display_name(board):
    if board.startswith("B04-2"):
        return board + "_CONV1"
    if board.startswith("B07-1"):
        return board + "_POOL2"
    return board


def all_boards():
    boards = []
    for fn in sorted(os.listdir(PART)):
        if fn.endswith("_final.json"):
            boards += [nb["name"] for nb in
                       json.load(open(os.path.join(PART, fn), encoding="utf-8"))["new_boards"]]
    return boards


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--window", required=True)
    ap.add_argument("--reuse-pilot", action="store_true")
    ap.add_argument("--only", default="", help="process one board only")
    ap.add_argument("--start", type=int, default=0, help="resume from this index")
    a = ap.parse_args()

    boards = all_boards()
    if a.only:
        boards = [b for b in boards if b == a.only]
        if not boards:
            raise SystemExit("board not found: " + a.only)
    else:
        boards = boards[a.start:]

    log = []
    for idx, board in enumerate(boards, 1):
        name = display_name(board)
        print("[%d/%d] %s -> %s" % (idx, len(boards), board, name), flush=True)
        rec = {"board": board, "name": name}

        if board == "B04-2A" and a.reuse_pilot:
            pcb_uuid = PILOT_UUID
            rec["reused"] = True
        else:
            # The host createPcb API fails intermittently and its connector
            # crashes after a handful of rapid calls.  Retry with backoff and
            # stop cleanly on NO_CONNECTOR so progress is preserved for resume.
            data, out, err = None, "", ""
            for attempt in range(3):
                rc, data, out, err = run(["easyeda", "board", "new",
                                          "--project", PROJECT_UUID,
                                          "--name", name, "--window", a.window])
                if data and data.get("ok"):
                    break
                if "NO_CONNECTOR" in out or "no EasyEDA connector" in out:
                    print("  CONNECTOR DOWN -- stopping for resume", flush=True)
                    rec.update(ok=False, stage="connector-down", out=out[:1000])
                    log.append(rec)
                    _flush(log)
                    sys.exit(2)
                print("  board.new attempt %d failed, backoff..." % (attempt + 1),
                      flush=True)
                time.sleep(3 * (attempt + 1))
            if not data or not data.get("ok"):
                print("  BOARD NEW FAIL", out[:400], err[:200], flush=True)
                rec.update(ok=False, stage="board-new", out=out[:2000], err=err[:1000])
                log.append(rec)
                break
            time.sleep(2.5)
            rows, listing = doc_list(a.window)
            pcb_uuid = next((u for t, n, u in rows if t == "pcb" and n == name), "")
            if not pcb_uuid:
                print("  UUID RESOLVE FAIL for", name, flush=True)
                rec.update(ok=False, stage="resolve", out=listing[:2000])
                log.append(rec)
                break
        rec["pcbUuid"] = pcb_uuid
        print("  pcb", pcb_uuid, flush=True)

        # One 64-pin header, with net names taken from the authoritative
        # split netlist (power pins frozen at 1-4 GND / 5-8 +5V / 9-10 +VLED).
        queue = build_queue(board)
        header = next((c for c in queue if c["ref"] == "J1"), None)
        if header is None:
            print("  NO HEADER in queue", flush=True)
            rec.update(ok=False, stage="header")
            log.append(rec)
            break
        nets = json.dumps(header["nets"], ensure_ascii=False, separators=(",", ":"))
        rc, data, out, err = run(
            ["easyeda", "pcb", "add-component",
             "--library", header["library"], "--uuid", header["uuid"],
             "--x", "5000", "--y", "-4100", "--designator", "J1",
             "--unique-id", header["uniqueId"], "--nets", nets,
             "--doc", pcb_uuid, "--window", a.window, "--project", PROJECT],
            timeout=90)
        ok = data is not None and data.get("ok") is True
        rec.update(addRc=rc, addOk=ok, addOut=out[:1200], addErr=err[:600])
        if not ok:
            print("  HEADER ADD FAIL", out[:300], err[:200], flush=True)
            log.append(rec)
            break
        power = {k: header["nets"].get(k) for k in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10")}
        rec["powerPins"] = power
        expected = {"1": "GND", "2": "GND", "3": "GND", "4": "GND",
                    "5": "+5V", "6": "+5V", "7": "+5V", "8": "+5V",
                    "9": "+VLED", "10": "+VLED"}
        rec["powerOk"] = power == expected
        if not rec["powerOk"]:
            print("  POWER PIN FAIL", power, flush=True)
            log.append(rec)
            break

        run(["easyeda", "pcb", "save", "--doc", pcb_uuid,
             "--window", a.window, "--project", PROJECT])
        run(["easyeda", "doc", "reload", "--doc", pcb_uuid,
             "--window", a.window, "--project", PROJECT])
        rc, data, out, err = run(["easyeda", "pcb", "list",
                                  "--doc", pcb_uuid, "--window", a.window,
                                  "--project", PROJECT])
        listed = ((data or {}).get("result") or {}).get("components", []) if data else []
        rec["listed"] = len(listed)
        rec["ok"] = len(listed) == 1
        print("  OK header + %d nets, readback %d part(s)" %
              (len(header["nets"]), len(listed)), flush=True)
        log.append(rec)
        _flush(log)
        time.sleep(3.0)

    rp = _flush(log)
    done = sum(1 for r in log if r.get("ok"))
    print("DONE", done, "/", len(boards), "->", rp, flush=True)
    if done != len(boards):
        sys.exit(1)


if __name__ == "__main__":
    main()
