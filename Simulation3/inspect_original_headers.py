import os
import re
from collections import Counter

DIR = r"D:\Document\tempPrj\74Series-CNN\Simulation3\original_74CNN-BRD"
POWER = {"GND", "+5V", "+VLED", "VCC", "VDD", "+3V3", "+3.3V"}


def parse(path):
    text = open(path, encoding="utf-8", errors="replace").read().splitlines()
    comps = {}
    i = 0
    # component blocks start with a line that is exactly '['
    while i < len(text):
        if text[i].strip() == "[":
            i += 1
            des = None
            fp = None
            pt = None
            while i < len(text) and text[i].strip() != "]":
                key = text[i].strip()
                val = text[i + 1].strip() if i + 1 < len(text) else ""
                if key == "DESIGNATOR":
                    des = val
                elif key == "FOOTPRINT":
                    fp = val
                elif key == "PARTTYPE":
                    pt = val
                i += 2
            if des:
                comps[des] = (fp, pt)
        i += 1
    pins = {}
    nets = {}
    i = 0
    while i < len(text):
        if text[i].strip() == "(":
            i += 1
            name = text[i].strip() if i < len(text) else ""
            plist = []
            i += 1
            while i < len(text) and text[i].strip() != ")":
                line = text[i].strip()
                if line:
                    m = re.match(r"^(.+?)-([0-9A-Za-z_]+)\s+", line)
                    if m:
                        plist.append((m.group(1), m.group(2)))
                i += 1
            nets[name] = plist
            for ref, pin in plist:
                pins.setdefault(ref, {})[pin] = name
        i += 1
    return comps, nets, pins


def main():
    for fn in sorted(os.listdir(DIR)):
        if not fn.endswith(".net"):
            continue
        path = os.path.join(DIR, fn)
        comps, nets, pins = parse(path)
        headers = [(d, fp, pt) for d, (fp, pt) in comps.items() if d.startswith("J") and len(pins.get(d, {})) >= 32]
        print("\n==", fn, "components", len(comps), "nets", len(nets))
        for d, fp, pt in headers:
            p = pins.get(d, {})
            pw = [k for k, v in p.items() if v in POWER]
            sig = [k for k, v in p.items() if v not in POWER]
            print(f"  {d:10} pins={len(p):2} power={len(pw):2} signal={len(sig):2} fp={fp} pt={pt}")
            print("    power pins:", ", ".join(f"{k}={p[k]}" for k in sorted(pw, key=lambda x: int(x) if x.isdigit() else x)))


if __name__ == "__main__":
    main()
