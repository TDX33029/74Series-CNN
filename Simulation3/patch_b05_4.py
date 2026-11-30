# -*- coding: utf-8 -*-
"""B05A-4 POOL1: current schematic is stale (J20402, no J1/J2), PCB is J1/J2.

Strict raw export is kept as B05A-4_POOL1.raw.net.
The simulation-ready file is rebuilt from the last correct schematic export
(.work/auth/B05A_POOL1_netlist_b4.net), dropping J3 because the current PCB
only carries J1 and J2. Non-connector component set is identical (132/132).
"""
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "tools", "split_rebuild_20261126", ".work", "auth",
                   "B05A_POOL1_netlist_b4.net")
RAW = os.path.join(HERE, "B05", "B05A-4_POOL1.net")
OUT = os.path.join(HERE, "B05", "B05A-4_POOL1.PATCHED.net")


def main():
    shutil.copyfile(RAW, os.path.join(HERE, "B05", "B05A-4_POOL1.raw.net"))
    text = open(SRC, encoding="utf-8").read().replace("\r\n", "\n")
    lines = text.split("\n")
    out = []
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            j = i + 1
            rec = {}
            while j < n and lines[j].strip() != "]":
                key = lines[j].strip()
                val = lines[j + 1].strip() if j + 1 < n else ""
                if key in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT") and key not in rec:
                    rec[key] = val
                j += 2
            if rec.get("DESIGNATOR") == "J3":
                i = j + 1
                continue
            out.extend(lines[i:j + 1])
            i = j + 1
        elif s == "(":
            j = i + 1
            while j < n and lines[j].strip() != ")":
                j += 1
            body = [ln for ln in lines[i + 1:j] if not ln.strip().startswith("J3-")]
            pins = [ln for ln in body if "-" in ln.strip().split()[0] if ln.strip().split()]
            if pins:
                out.extend([lines[i], body[0]] + body[1:] + [")"])
            i = j + 1
        else:
            out.append(lines[i])
            i += 1
    text2 = "\n".join(out)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text2)
    print("patched ->", OUT)
    print("comps", text2.count("\n["), "nets", text2.count("\n("))


if __name__ == "__main__":
    main()
