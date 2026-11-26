import sys, re, collections

# Parse Gerber G36 region polygons; report bbox and approx area per region.
def parse(path):
    regions = []
    cur = None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if line == "G36*":
                cur = []
                continue
            if line == "G37*":
                if cur and len(cur) >= 3:
                    xs = [p[0] for p in cur]; ys = [p[1] for p in cur]
                    # shoelace
                    area = 0.0
                    for i in range(len(cur)):
                        x1,y1 = cur[i]; x2,y2 = cur[(i+1)%len(cur)]
                        area += x1*y2 - x2*y1
                    area = abs(area)/2
                    regions.append({
                        "n": len(cur),
                        "xmin": min(xs), "xmax": max(xs),
                        "ymin": min(ys), "ymax": max(ys),
                        "area": area,
                    })
                cur = None
                continue
            if cur is not None:
                m = re.search(r"X(-?\d+)Y(-?\d+)D0[12]\*", line)
                if m:
                    cur.append((int(m.group(1))/1e5, int(m.group(2))/1e5))
    return regions

for path in sys.argv[1:]:
    regs = parse(path)
    name = path.split("/")[-1]
    print(f"\n===== {name}: {len(regs)} regions =====")
    big = [r for r in regs if r["area"] > 10]
    print(f"  regions with area>10 mm2: {len(big)}")
    for r in sorted(big, key=lambda x:-x["area"])[:12]:
        print(f"    pts={r['n']:5d} area={r['area']:10.2f} bbox=({r['xmin']:.1f},{r['ymin']:.1f})-({r['xmax']:.1f},{r['ymax']:.1f}) size={r['xmax']-r['xmin']:.1f}x{r['ymax']-r['ymin']:.1f}")
    small = [r for r in regs if r["area"] <= 10]
    if small:
        print(f"  small regions (<=10mm2): {len(small)}, total area={sum(r['area'] for r in small):.2f}")
