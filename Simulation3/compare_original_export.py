import os
import re

NEW = r"D:\Document\tempPrj\74Series-CNN\Simulation3\original_74CNN-BRD"
OLD = r"D:\Document\tempPrj\74Series-CNN\Simulation\final_sim_20261121\eda_export\boards"
WANTED = [
    "B01_SUPERVISOR", "B02_TIMING", *[f"B03-{i}_MEMORY" for i in range(1, 9)],
    "B11-1_BUSFAB", "B11-2_BUSFAB", "B12-1_HOSTIO", "B12-2_HOSTIO", "B12-3_HOSTIO", "B13_LUT_REF",
]


def parse(path):
    text = open(path, encoding="utf-8", errors="replace").read().splitlines()
    nets = {}
    i = 0
    while i < len(text):
        if text[i].strip() == "(":
            i += 1
            name = text[i].strip() if i < len(text) else ""
            pins = set()
            i += 1
            while i < len(text) and text[i].strip() != ")":
                m = re.match(r"^(.+?)-([0-9A-Za-z_]+)\s+", text[i].strip())
                if m:
                    pins.add((m.group(1), m.group(2)))
                i += 1
            nets[name] = pins
        i += 1
    return nets


def main():
    for name in WANTED:
        a = parse(os.path.join(NEW, name + ".net"))
        b = parse(os.path.join(OLD, name + ".txt"))
        keys = set(a) | set(b)
        bad = []
        for k in keys:
            if a.get(k) != b.get(k):
                bad.append(k)
        print(f"{name:18} nets_new={len(a):3} nets_old={len(b):3} same={len(keys)-len(bad):3} diff={len(bad):3}")
        for k in bad[:5]:
            print("  DIFF", k, "new", sorted(a.get(k, set()))[:8], "old", sorted(b.get(k, set()))[:8])


if __name__ == "__main__":
    main()
