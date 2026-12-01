# -*- coding: utf-8 -*-
"""Patch B04R C1 spatial-last comparator straps.

In the current B04R render, U144 (SP0..SP7 compare) and U161 (SP8/SP9
compare) have all P inputs tied to GND, so SP_LAST asserts at SP=0 and C1
terminates after the first spatial point (C1 OUT=8 instead of 4608).

The intended straps are the 575 code used by the legacy B04 C1:
  U144 P0..P5 = 1, P6/P7 = 0  -> low byte 0x3F
  U161 P0 = 0, P1 = 1        -> bit 9:8 = 0b10 (512)
Together: 512 + 63 = 575 (0x23F), the last of 576 spatial points.

This is a simulation-model patch. The same strap fix must be applied to the
B04R EDA schematic before B04R PCB routing is accepted.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Simulation3", "current_full_compat.json")
DST = os.path.join(HERE, "Simulation3", "current_full_compat_patch1.json")

REPL = {}
for pin in (2, 4, 6, 8, 11, 13):          # U144 P0..P5
    REPL[f"B04R_CONV1-11|B04R_CONV1_11__U144.{pin}"] = "G::+5V"
REPL["B04R_CONV1-11|B04R_CONV1_11__U161.4"] = "G::+5V"   # U161 P1


def main():
    d = json.load(open(SRC, encoding="utf-8"))
    pins = d["pins"]
    changed = 0
    for k, v in REPL.items():
        if k not in pins:
            raise SystemExit("missing pin " + k)
        pins[k] = v
        changed += 1
    nets = {}
    for pk, nk in pins.items():
        nets.setdefault(nk, []).append(pk)
    for nk in nets:
        nets[nk].sort()
    d["nets"] = nets
    d.setdefault("meta", {})["b04r_c1_sp_strap_fix"] = changed
    json.dump(d, open(DST, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    print("changed", changed, "pins", len(pins), "nets", len(nets), "->", DST)


if __name__ == "__main__":
    main()
