import re, math, json, collections, sys
from shapely.geometry import Polygon, LineString, Point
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

def parse_gerber(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    apertures = {}
    regions = []          # list of list-of-points (closed, with arcs tessellated)
    section = None
    cur = None
    xp = yp = 0.0
    cur_d = {"D10": None}  # current aperture D-code
    flashes = []          # (x, y, dcode) D03
    tracks = []           # (x1,y1,x2,y2,width)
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
            if m: areas_declared = int(m.group(1))
            continue
        m = re.match(r"%ADD(\d+)([CRO])([\d.]+)(?:X([\d.]+))?", s)
        if m:
            d = int(m.group(1)); typ = m.group(2)
            a = float(m.group(3)); b = float(m.group(4) or m.group(3))
            apertures[d] = (typ, a, b)
            continue
        m = re.match(r"G54D(\d+)", s)
        if m:
            cur_d = int(m.group(1))
            continue
        if s == "G36*":
            cur = []
            continue
        if s == "G37*":
            if cur and len(cur) >= 3:
                regions.append(cur)
            cur = None
            continue
        m = re.match(r"G0([123])X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([12])", s)
        if not m:
            continue
        op = m.group(1); nx = int(m.group(2)) / 1e5; ny = int(m.group(3)) / 1e5
        i = int(m.group(4)) / 1e5 if m.group(4) else 0.0
        j = int(m.group(5)) / 1e5 if m.group(5) else 0.0
        dcode = m.group(6)
        if dcode == "2":
            xp, yp = nx, ny
            if cur is not None and not cur:
                cur.append((xp, yp))
            continue
        # D01 or D03
        if op == "1":
            if cur is not None and (not cur or (xp, yp) != cur[-1]):
                cur.append((xp, yp))
            xp, yp = nx, ny
        else:  # arc
            cx, cy = xp + i, yp + j
            r = math.hypot(xp - cx, yp - cy)
            a0 = math.atan2(yp - cy, xp - cx)
            a1 = math.atan2(ny - cy, nx - cx)
            if op == "3":  # CCW
                span = (a1 - a0) % (2 * math.pi)
            else:          # CW
                span = -((a0 - a1) % (2 * math.pi))
            nseg = max(2, min(400, int(abs(span) * r / 0.05) + 1))
            for k in range(1, nseg + 1):
                a = a0 + span * k / nseg
                px, py = cx + r * math.cos(a), cy + r * math.sin(a)
                if cur is not None:
                    cur.append((px, py))
            xp, yp = nx, ny
        if dcode == "3":
            flashes.append((xp, yp, cur_d))
        elif dcode == "1" and section == "track":
            pass
    return apertures, regions, flashes, lines

# Parse tracks separately (G01 D01 inside copper regions are outlines; track G01 D01 with D02 moves outside G36)

def parse_tracks(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    section = None
    cur_d = 10
    x = y = 0.0
    sx = sy = 0.0
    tracks = []
    for raw in lines:
        s = raw.strip()
        if s.startswith("G04"):
            if "Track Start" in s: section = "track"
            elif "Track End" in s: section = None
            continue
        m = re.match(r"G54D(\d+)", s)
        if m: cur_d = int(m.group(1)); continue
        m = re.match(r"G01X(-?\d+)Y(-?\d+)D0([12])", s)
        if not m: continue
        nx, ny = int(m.group(1)) / 1e5, int(m.group(2)) / 1e5
        d = m.group(3)
        if d == "2":
            sx, sy = nx, ny
        elif d == "1" and section == "track":
            tracks.append((sx, sy, nx, ny, cur_d))
            sx, sy = nx, ny
    return tracks

def poly_stats(regions):
    out = []
    for pts in regions:
        try:
            poly = Polygon(pts)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if poly.is_empty: continue
            out.append(poly)
        except Exception:
            pass
    return out

def main():
    layer_polys = {}
    for name, file in LAYERS.items():
        ap, regs, flashes, lines = parse_gerber(BASE + file)
        polys = poly_stats(regs)
        polys.sort(key=lambda p: -p.area)
        layer_polys[name] = polys
        print(f"\n===== {name} ({file}) =====")
        print(f"  raw polygons: {len(regs)}, valid: {len(polys)}, flashes: {len(flashes)}")
        for idx, p in enumerate(polys[:6]):
            b = p.bounds
            print(f"  #{idx}: area={p.area:9.2f} bbox=({b[0]:.2f},{b[1]:.2f})-({b[2]:.2f},{b[3]:.2f}) "
                  f"size={b[2]-b[0]:.2f}x{b[3]-b[1]:.2f} exterior_pts={len(p.exterior.coords)} holes={len(p.interiors)}")
        print(f"  small polygons area<10: {sum(1 for p in polys if p.area<10)}")

if __name__ == "__main__":
    main()
