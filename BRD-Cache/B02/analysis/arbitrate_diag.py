"""Diagnostic: verify Gerber line-pattern coverage and aperture context near disputed points."""
import re, collections

BASE = "D:/Document/tempPrj/74Series-CNN/BRD-Cache/B02/gerber_extracted/"
FILES = ["Gerber_InnerLayer1.G1", "Gerber_InnerLayer3.G3", "Gerber_InnerLayer4.G4", "Gerber_BottomLayer.GBL"]

LINE_RE = re.compile(r"G0([123])X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])")

for f in FILES:
    lines = open(BASE + f, encoding="utf-8", errors="replace").read().splitlines()
    unmatched = collections.Counter()
    section = None
    for raw in lines:
        s = raw.strip()
        if s.startswith("G04"):
            if "Copper Start" in s: section = "copper"
            elif "Copper End" in s: section = None
            elif "Pad Start" in s: section = "pad"
            elif "Pad End" in s: section = None
            elif "Via Start" in s: section = "via"
            elif "Via End" in s: section = None
            elif "Track Start" in s: section = "track"
            elif "Track End" in s: section = None
            elif "TearDrop Start" in s: section = "tear"
            elif "TearDrop End" in s: section = None
            continue
        if not s or s in ("G36*", "G37*", "G75*"):
            continue
        if s.startswith("%") or s.startswith("G54D"):
            continue
        if LINE_RE.match(s):
            continue
        unmatched[(section, s[:40])] += 1
    print(f"\n=== {f}: unmatched patterns ===")
    for (sec, pat), n in unmatched.most_common(12):
        print(f"  section={sec} n={n} pattern={pat}")

# aperture context near disputed coords
for f, target in [("Gerber_InnerLayer1.G1", (3860800, -2413000)),
                  ("Gerber_InnerLayer3.G3", (3860800, -2413000)),
                  ("Gerber_BottomLayer.GBL", (8409838, -2150999)),
                  ("Gerber_BottomLayer.GBL", (8409838, -1841119))]:
    lines = open(BASE + f, encoding="utf-8", errors="replace").read().splitlines()
    cur_d = None; section = None; hits = []
    for i, raw in enumerate(lines):
        s = raw.strip()
        if s.startswith("G04"):
            if " Start" in s: section = s
            elif " End" in s: section = None
        if s.startswith("G54D"): cur_d = int(s[4:].rstrip("*"))
        m = LINE_RE.match(s)
        if m and (int(m.group(2)), int(m.group(3))) == target:
            hits.append((i + 1, cur_d, s, section))
    print(f"\n=== {f} hits at {target} ===")
    for h in hits[:20]:
        print(f"  line {h[0]} aperture={h[1]} section={h[3]} :: {h[2]}")
