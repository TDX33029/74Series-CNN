import csv
import hashlib
import os
import re
from collections import defaultdict

DIR = r"D:\Document\tempPrj\74Series-CNN\Simulation3\original_74CNN-BRD"
POWER = {"GND", "+5V", "+VLED", "VCC", "VDD", "+3V3", "+3.3V"}
GROUP = {
    "B01": "B01_SUPERVISOR", "B02": "B02_TIMING",
    **{f"B03-{i}": "B03_MEMORY" for i in range(1, 9)},
    "B11": "B11_BUSFAB", "B12": "B12_HOSTIO", "B13": "B13_LUT",
}


def parse(path):
    text = open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
    lines = text.split("\n")
    comps, nets = {}, {}
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            rec = {}
            j = i + 1
            while j < n and lines[j].strip() != "]":
                key = lines[j].strip()
                val = lines[j + 1].strip() if j + 1 < n else ""
                if key in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT") and key not in rec:
                    rec[key] = val
                j += 2
            ref = rec.get("DESIGNATOR", "")
            if ref:
                comps[ref] = rec
            i = j + 1
        elif s == "(":
            name = lines[i + 1].strip() if i + 1 < n else ""
            j = i + 2
            pins = []
            while j < n and lines[j].strip() != ")":
                tok = lines[j].strip().split()
                if tok and "-" in tok[0]:
                    rp = tok[0]
                    k = rp.index("-")
                    pins.append((rp[:k], rp[k + 1:]))
                j += 1
            if name:
                nets.setdefault(name, set()).update(pins)
            i = j + 1
        else:
            i += 1
    return comps, nets


def main():
    rows = []
    header_rows = []
    for fn in sorted(os.listdir(DIR)):
        if not fn.endswith(".net"):
            continue
        board = fn[:-4]
        path = os.path.join(DIR, fn)
        comps, nets = parse(path)
        sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
        headers = []
        for ref in comps:
            if ref.startswith("J") and len(comps[ref]) and ref in [r for r, _ in []]:
                pass
        # header pins from nets
        hp = defaultdict(dict)
        for name, pins in nets.items():
            for r, p in pins:
                if r.startswith("J"):
                    hp[r][p] = name
        for ref, pins in sorted(hp.items()):
            if len(pins) < 32:
                continue
            pw = [p for p, n in pins.items() if n in POWER]
            sig = [p for p, n in pins.items() if n not in POWER]
            headers.append(ref)
            header_rows.append({
                "board": board, "header": ref, "pins": len(pins),
                "power_pins": len(pw), "signal_pins": len(sig),
                "power_pin_numbers": ",".join(sorted(pw, key=lambda x: int(x) if x.isdigit() else 999)),
                "footprint": comps.get(ref, {}).get("FOOTPRINT", ""),
            })
        rows.append({
            "board": board,
            "group": GROUP.get(board.split("_")[0].split("-")[0], "?"),
            "file": fn,
            "parts": len(comps),
            "nets": len(nets),
            "pins": sum(len(v) for v in nets.values()),
            "headers": ";".join(headers),
            "role": "original 74CNN-BRD EDA export",
            "sha256": sha,
        })
    with open(os.path.join(DIR, "MANIFEST.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(DIR, "HEADERS.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(header_rows[0].keys()))
        w.writeheader()
        w.writerows(header_rows)
    print("boards", len(rows), "headers", len(header_rows))
    for r in rows:
        print(r["board"], r["parts"], r["nets"], r["headers"])


if __name__ == "__main__":
    main()
