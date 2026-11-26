import re, math, json, collections
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union

BASE = "D:/Document/tempPrj/74Series-CNN/BRD-Cache/B02/gerber_extracted/"
LAYERS = {
    "Top":    "Gerber_TopLayer.GTL",
    "Inner1": "Gerber_InnerLayer1.G1",
    "Inner2": "Gerber_InnerLayer2.G2",
    "Inner3": "Gerber_InnerLayer3.G3",
    "Inner4": "Gerber_InnerLayer4.G4",
    "Bottom": "Gerber_BottomLayer.GBL",
}
MIL = 0.0254

def parse_gerber(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    apertures = {}
    regions = []
    section = None
    cur = None
    xp = yp = 0.0
    cur_d = 10
    flashes = []      # (x,y,dcode,section)
    tracks = []       # (x1,y1,x2,y2,width_mm,section)
    declared = None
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
            m = re.match(r"G04\s+Copper Areas:\s*(\d+)", s)
            if m: declared = int(m.group(1))
            continue
        m = re.match(r"%ADD(\d+)([CRO])([\d.]+)(?:X([\d.]+))?", s)
        if m:
            d = int(m.group(1)); typ = m.group(2)
            a = float(m.group(3)); b = float(m.group(4) or m.group(3))
            apertures[d] = (typ, a, b)
            continue
        m = re.match(r"G54D(\d+)", s)
        if m:
            cur_d = int(m.group(1)); continue
        if s == "G36*":
            cur = []; continue
        if s == "G37*":
            if cur and len(cur) >= 3: regions.append(cur)
            cur = None; continue
        m = re.match(r"G0([123])X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])", s)
        if not m: continue
        op = m.group(1); nx = int(m.group(2)) / 1e5; ny = int(m.group(3)) / 1e5
        i = int(m.group(4)) / 1e5 if m.group(4) else 0.0
        j = int(m.group(5)) / 1e5 if m.group(5) else 0.0
        dc = m.group(6)
        if dc == "2":
            if cur is not None and not cur: cur.append((xp, yp))
            xp, yp = nx, ny
            continue
        if dc == "3":
            flashes.append((xp, yp, cur_d, section))
            xp, yp = nx, ny
            continue
        # D01 draw
        if op == "1":
            if cur is not None and (not cur or (xp, yp) != cur[-1]): cur.append((xp, yp))
            xp, yp = nx, ny
            if section == "track":
                w = apertures.get(cur_d, ("C", 0.2, 0.2))[1]
                tracks.append((xp, yp, nx, ny, w))  # will fix order
        else:
            cx, cy = xp + i, yp + j
            r = math.hypot(xp - cx, yp - cy)
            a0 = math.atan2(yp - cy, xp - cx); a1 = math.atan2(ny - cy, nx - cx)
            span = (a1 - a0) % (2 * math.pi) if op == "3" else -((a0 - a1) % (2 * math.pi))
            nseg = max(2, min(500, int(abs(span) * r / 0.03) + 1))
            for k in range(1, nseg + 1):
                a = a0 + span * k / nseg
                if cur is not None: cur.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            xp, yp = nx, ny
    return apertures, regions, flashes, tracks, declared

def polys_from(regions):
    out = []
    for pts in regions:
        try:
            p = Polygon(pts)
            if not p.is_valid:
                p = p.buffer(0)
            if p.is_empty: continue
            if p.geom_type == "MultiPolygon":
                for q in p.geoms:
                    if not q.is_empty: out.append(q)
            else:
                out.append(p)
        except Exception: pass
    return out

def anno_to_poly(x, y, d, apertures):
    ap = apertures.get(d, ("C", 0.2, 0.2))
    typ, a, b = ap
    if typ == "C":
        return Point(x, y).buffer(a / 2, 16)
    if typ == "R":
        return box(x - a / 2, y - b / 2, x + a / 2, y + b / 2)
    # oval approx bbox
    return box(x - a / 2, y - b / 2, x + a / 2, y + b / 2)

def load_pins():
    d = json.load(open(BASE + "FlyingProbeTesting.json", encoding="utf-8", errors="replace"))
    f = d["pins"]["fields"]; rows = d["pins"]["rows"]
    idx = {k: i for i, k in enumerate(f)}
    out = []
    for r in rows:
        out.append({
            "pin": r[idx["PIN_NO"]], "name": r[idx["PIN_NAME"]],
            "x": r[idx["PIN_X"]] * MIL, "y": r[idx["PIN_Y"]] * MIL,
            "layer": r[idx["LAYER"]], "type": r[idx["PIN_TYPE"]],
            "net": r[idx["NET_NAME"]], "shape": r[idx["PAD_SHAPE"]],
            "sx": r[idx["PAD_SIZEX"]] * MIL, "sy": r[idx["PAD_SIZEY"]] * MIL,
            "hole": r[idx["HOLE_SIZE"]] * MIL,
        })
    return out

def main():
    data = {}
    for name, file in LAYERS.items():
        ap, regs, flashes, tracks, declared = parse_gerber(BASE + file)
        polys = polys_from(regs)
        polys.sort(key=lambda p: -p.area)
        data[name] = dict(ap=ap, regs=regs, polys=polys, flashes=flashes, tracks=tracks, declared=declared)
        big = polys[0]
        # classify flashes by section and aperture size
        sec = collections.Counter(s for x, y, d, s in flashes)
        # via pads: section == via ; pad flashes: section == pad
        vias = [(x, y, d) for x, y, d, s in flashes if s == "via"]
        pads = [(x, y, d) for x, y, d, s in flashes if s == "pad"]
        print(f"\n===== {name} =====")
        print(f" declared copper areas={declared}, polygons parsed={len(regs)}, flashes={len(flashes)} (via={len(vias)}, pad={len(pads)}, other={dict(sec)})")
        print(f" main plane: area={big.area:.2f} bbox={tuple(round(v,2) for v in big.bounds)} holes={len(big.interiors)}")
        # hole areas on main plane
        hs = []
        for ring in big.interiors:
            hp = Polygon(ring)
            hs.append(hp.area)
        hs.sort()
        print(f" anti-pad holes: n={len(hs)}, total removed={sum(hs):.2f} mm2, median={hs[len(hs)//2]:.3f}, min={hs[0]:.3f}, max={hs[-1]:.3f}")
        print(f" top 8 holes: {[round(v,2) for v in hs[-8:]]}")
        # copper fill ratio
        b = big.bounds
        board = box(*b)
        print(f" fill ratio vs board bbox: {big.area/board.area*100:.1f}%")
        # tracks
        if tracks:
            ws = [t[4] for t in tracks]
            print(f" tracks: n={len(tracks)}, width min/median/max={min(ws):.3f}/{sorted(ws)[len(ws)//2]:.3f}/{max(ws):.3f} mm")
        # via apertures
        vd = collections.Counter(d for x, y, d in vias)
        print(f" via aperture D-code counts: {dict(vd)}")
        for d, c in vd.items():
            print(f"   D{d} = {ap.get(d)}, count={c}")
    # pins
    pins = load_pins()
    print("\n\n===== POWER PINS =====")
    for net in ["+5V", "+VLED", "GND"]:
        ps = [p for p in pins if p["net"] == net]
        print(f"\n--- {net}: {len(ps)} rows ---")
        xs = [p["x"] for p in ps]; ys = [p["y"] for p in ps]
        print(f"  coordinate range: X {min(xs):.2f}~{max(xs):.2f} mm, Y {min(ys):.2f}~{max(ys):.2f} mm")
        bylayer = collections.Counter(p["layer"] for p in ps)
        print(f"  layers: {dict(bylayer)}")
        # unique coordinate count
        uniq = collections.Counter((round(p["x"], 3), round(p["y"], 3), p["layer"]) for p in ps)
        print(f"  unique positions: {len(uniq)}")
        # pad size stats
        sxs = [p["sx"] for p in ps if p["sx"] > 0]
        if sxs: print(f"  pad SIZEX range: {min(sxs):.3f}~{max(sxs):.3f} mm")
        # print +VLED bottom pins (22)
        if net == "+VLED":
            bp = [p for p in ps if p["layer"] == "B"]
            for p in bp:
                print(f"    B pin {p['name']:<18} at ({p['x']:7.3f},{p['y']:8.3f}) shape={p['shape']} size={p['sx']:.2f}x{p['sy']:.2f} hole={p['hole']:.2f}")
        if net == "+5V":
            bp = [p for p in ps if p["layer"] == "B"]
            for p in bp:
                print(f"    B pin {p['name']:<18} at ({p['x']:7.3f},{p['y']:8.3f}) shape={p['shape']} size={p['sx']:.2f}x{p['sy']:.2f} hole={p['hole']:.2f}")
        # GND bottom pins
        if net == "GND":
            bp = [p for p in ps if p["layer"] == "B"]
            for p in bp:
                print(f"    B pin {p['name']:<18} at ({p['x']:7.3f},{p['y']:8.3f}) shape={p['shape']} size={p['sx']:.2f}x{p['sy']:.2f} hole={p['hole']:.2f}")

if __name__ == "__main__":
    main()
