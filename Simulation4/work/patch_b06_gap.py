# -*- coding: utf-8 -*-
"""Restore the B06 devices that the 2026-12-06 split-rebuild export dropped.

Measured 2026-12-06: the official-bridge netlists for B06A_CONV2 boards 8/9/10
are missing 24 logic ICs (U8001/8002 counters+comparator, 16x CD74HC283
adders, 4x SN74HC157 muxes, 2 unlabelled) plus 37 LED/driver parts on board 8.
Their disappearance is exactly why C2 never produces data:

    C2 per-point MAC=72 LD=18  -> accumulator fine
    C2OUT  nonzero=0           -> nothing ever written
    WE-rise DATA bus all-zero  -> the adder chain that forms C2_OUT_DATA*
                                  is absent, so the buffer drives 0/z

Authority for the repair is ``B06R_CONV2_model.json`` -- the post-repair model
of the same ten boards (772 devices) whose per-board counts match the current
export exactly on boards 1..7 (12/103/42/73/71/50/98) and exceed it only on
8/9/10 (113/104/106 vs 66/99/97).

This patches ``merged_72.json`` in place (backup written next to it) so the
structural DUT can be regenerated without waiting for the EDA side to be
fixed.  Net names are merged with the same rule the merger uses:
hierarchical / plain names global, ``$``/``AUTO_`` board-local.
"""
import json
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MERGED = os.environ.get("CNN74_MERGED_TARGET") or os.path.join(ROOT, "Simulation4", "work", "merged_72.json")
MODEL = os.path.join(ROOT, "tools", "split_rebuild_20261126", ".work", "auth",
                     "B06R_CONV2_model.json")

# current export board name  <-  authority model board name
BOARD_MAP = {
    "B06R-8": "B06A_CONV2_b8",
    "B06R-9": "B06A_CONV2_b9",
    "B06R-10": "B06A_CONV2_b10",
}


def net_key(board, name):
    if name.startswith(("$", "AUTO_")):
        return "%s::%s" % (board, name)
    return "G::" + name


def main():
    merged = json.load(open(MERGED, encoding="utf-8"))
    model = json.load(open(MODEL, encoding="utf-8"))

    devs = model["devices"]
    dpins = model["dev_pins"]
    if len(devs) != len(dpins):
        raise SystemExit("devices/dev_pins length mismatch")

    ts = time.strftime("%Y%m%d_%H%M%S")
    bak = MERGED + ".bak_b06gap_" + ts
    shutil.copy2(MERGED, bak)
    print("backup ->", bak)

    added_comp = added_pin = 0
    per_board = {}
    for dev, pmap in zip(devs, dpins):
        src_board = dev["board"]
        if src_board not in BOARD_MAP:
            continue
        board = BOARD_MAP[src_board]
        ref = dev["ref"]
        q = "%s|%s" % (board, ref)
        if q in merged["comps"]:
            continue

        parttype = dev.get("name") or dev.get("dev") or ""
        merged["comps"][q] = {
            "parttype": parttype,
            "footprint": dev.get("fp"),
            "board": board,
            "module": "B06",
            "ref": ref,
        }
        added_comp += 1

        for pin, netname in pmap.items():
            if not netname:
                continue
            key = net_key(board, netname)
            pq = "%s|%s.%s" % (board, ref, pin)
            old = merged["pins"].get(pq)
            if old is not None and old != key:
                # never silently rewire an existing pin
                print("  CONFLICT %s was %s now %s (skip)" % (pq, old, key))
                continue
            merged["pins"][pq] = key
            merged["nets"].setdefault(key, [])
            if pq not in merged["nets"][key]:
                merged["nets"][key].append(pq)
                added_pin += 1

        per_board[board] = per_board.get(board, 0) + 1

    for key in merged["nets"]:
        merged["nets"][key] = sorted(set(merged["nets"][key]))

    merged["meta"]["b06_gap_repair"] = {
        "stamp": ts,
        "authority": os.path.relpath(MODEL, ROOT),
        "backup": os.path.basename(bak),
        "boards": BOARD_MAP,
        "components_added": added_comp,
        "pins_added": added_pin,
        "per_board": per_board,
        "reason": "2026-12-06 split-rebuild export dropped B06R-8/9/10 logic ICs; "
                  "C2 adder chain absent -> C2OUT all zero",
    }

    with open(MERGED, "w", encoding="utf-8", newline="\n") as f:
        json.dump(merged, f, ensure_ascii=False, indent=1)

    print("components added: %d" % added_comp)
    print("pins added      : %d" % added_pin)
    for b, n in sorted(per_board.items()):
        print("  %-20s +%d" % (b, n))
    print("comps total %d  nets total %d  pins total %d"
          % (len(merged["comps"]), len(merged["nets"]), len(merged["pins"])))
    print("wrote", MERGED)
    return 0


if __name__ == "__main__":
    sys.exit(main())
