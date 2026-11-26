"""B02 Gerber geometry arbitration - exact vector measurement of three disputed points.

Uses Shapely 2.1.2: no rasterization. G36 polygons (with G02/G03 arc flattening to
<=0.01 mm chord error), D03 flashes (aperture shapes), D01 tracks (aperture width).
All coordinates in mm (Gerber int / 1e5).

Disputed points:
  P1 U2002_20 (+5V)  (38.608, -24.130): Inner1/Inner3 copper near PTH pad
  P2 R2029_1  (+VLED)(84.098, -21.510): Bottom pad -> via / track width
  P3 R2031_1  (+VLED)(84.098, -18.411): Bottom pad -> via, Inner4 copper coverage
"""
import re, math, json, collections
from shapely.geometry import Polygon, Point, LineString, MultiPolygon, box
from shapely.ops import unary_union

BASE = "D:/Document/tempPrj/74Series-CNN/BRD-Cache/B02/gerber_extracted/"
LAYERS = {
    "Top": "Gerber_TopLayer.GTL",
    "Inner1": "Gerber_InnerLayer1.G1",
    "Inner2": "Gerber_InnerLayer2.G2",
    "Inner3": "Gerber_InnerLayer3.G3",
    "Inner4": "Gerber_InnerLayer4.G4",
    "Bottom": "Gerber_BottomLayer.GBL",
}
MIL = 0.0254

LINE_RE = re.compile(r"G0([123])X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])")
AP_RE = re.compile(r"%ADD(\d+)([CRO]),([\d.]+)(?:X([\d.]+))?")

# arc flattening: number of segments so chord/sagitta error < 0.01 mm
ARC_MAX_CHORD = 0.01


def flatten_arc(xp, yp, nx, ny, i, j, clockwise):
    cx, cy = xp + i, yp + j
    r = math.hypot(xp - cx, yp - cy)
    a0 = math.atan2(yp - cy, xp - cx)
    a1 = math.atan2(ny - cy, nx - cx)
    if clockwise:  # G02
        span = -((a0 - a1) % (2 * math.pi))
    else:          # G03
        span = (a1 - a0) % (2 * math.pi)
    if abs(span) < 1e-12:
        return []
    nseg = max(2, int(abs(span) * r / ARC_MAX_CHORD) + 1)
    pts = []
    for k in range(1, nseg + 1):
        a = a0 + span * k / nseg
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def parse_gerber(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    apertures = {}
    regions = []          # list of (points, section) for G36 polygons
    section = None
    cur = None
    xp = yp = 0.0
    cur_d = 10
    flashes = []          # (x, y, dcode, section, line_no)
    tracks = []           # dicts: x1,y1,x2,y2,width,section,aperture,line_no, is_arc
    for lineno, raw in enumerate(lines, 1):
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
        m = AP_RE.match(s)
        if m:
            d = int(m.group(1)); typ = m.group(2)
            a = float(m.group(3)); b = float(m.group(4) or m.group(3))
            apertures[d] = (typ, a, b)
            continue
        if s.startswith("G54D"):
            cur_d = int(s[4:].rstrip("*"))
            continue
        if s == "G36*":
            cur = []
            continue
        if s == "G37*":
            if cur and len(cur) >= 3:
                regions.append((cur, section))
            cur = None
            continue
        m = LINE_RE.match(s)
        if not m:
            continue
        op = m.group(1)
        nx = int(m.group(2)) / 1e5
        ny = int(m.group(3)) / 1e5
        i = int(m.group(4)) / 1e5 if m.group(4) else 0.0
        j = int(m.group(5)) / 1e5 if m.group(5) else 0.0
        dc = m.group(6)
        if dc == "2":
            if cur is not None and not cur:
                cur.append((xp, yp))
            xp, yp = nx, ny
            continue
        if dc == "3":
            flashes.append((xp, yp, cur_d, section, lineno))
            xp, yp = nx, ny
            continue
        # D01 draw
        w = apertures.get(cur_d, ("C", 0.2, 0.2))[1]
        if op == "1":
            if cur is not None and (not cur or (xp, yp) != cur[-1]):
                cur.append((xp, yp))
            tracks.append(dict(x1=xp, y1=yp, x2=nx, y2=ny, width=w,
                               section=section, ap=cur_d, line=lineno, arc=False))
            xp, yp = nx, ny
        else:
            arcpts = flatten_arc(xp, yp, nx, ny, i, j, op == "2")
            if cur is not None:
                cur.extend(arcpts)
            for p1, p2 in zip([(xp, yp)] + arcpts[:-1], arcpts):
                tracks.append(dict(x1=p1[0], y1=p1[1], x2=p2[0], y2=p2[1], width=w,
                                   section=section, ap=cur_d, line=lineno, arc=True))
            xp, yp = nx, ny
    return apertures, regions, flashes, tracks


def poly_from_points(pts):
    try:
        p = Polygon(pts)
        if not p.is_valid:
            p = p.buffer(0)
        if p.is_empty:
            return None
        return p
    except Exception:
        return None


def to_multipoly(p):
    if p is None or p.is_empty:
        return None
    if p.geom_type in ("Polygon", "MultiPolygon"):
        return p
    return None


def flash_geom(x, y, d, apertures):
    typ, a, b = apertures.get(d, ("C", 0.2, 0.2))
    if typ == "C":
        return Point(x, y).buffer(a / 2, 64)
    if typ == "R":
        return box(x - a / 2, y - b / 2, x + a / 2, y + b / 2)
    # oval: rectangle + two semicircles along the longer axis
    w, h = a, b
    r = min(w, h) / 2
    if w >= h:
        core = box(x - w / 2 + r, y - h / 2, x + w / 2 - r, y + h / 2)
        caps = [Point(x - w / 2 + r, y).buffer(r, 32), Point(x + w / 2 - r, y).buffer(r, 32)]
    else:
        core = box(x - w / 2, y - h / 2 + r, x + w / 2, y + h / 2 - r)
        caps = [Point(x, y - h / 2 + r).buffer(r, 32), Point(x, y + h / 2 - r).buffer(r, 32)]
    return unary_union([core] + caps)


def load_data():
    data = {}
    for name, fn in LAYERS.items():
        ap, regs, flashes, tracks = parse_gerber(BASE + fn)
        polys = []
        for pts, sec in regs:
            p = poly_from_points(pts)
            if p is not None:
                polys.append((p, sec, len(pts)))
        data[name] = dict(ap=ap, regions=regs, flashes=flashes, tracks=tracks, polys=polys)
    return data


def fmt(v):
    return f"{v:.6f}"


def section_summary(data, layer):
    d = data[layer]
    print(f"  {layer}: flashes by section: {dict(collections.Counter(f[3] for f in d['flashes']))}")
    print(f"  {layer}: G36 regions by section: {dict(collections.Counter(r[1] for r in d['regions']))}")
    print(f"  {layer}: tracks by section: {dict(collections.Counter(t['section'] for t in d['tracks']))}")


# ---------------------------------------------------------------- P1
def analyze_p1(data):
    print("\n" + "=" * 78)
    print("P1: U2002_20 (+5V) pad center (38.608, -24.130) on Inner1 / Inner3")
    print("=" * 78)
    pt = Point(38.608, -24.130)
    for layer in ("Inner1", "Inner3"):
        d = data[layer]
        print(f"\n--- {layer} ---")
        # main copper polygons: G36 regions in 'copper' section; report largest few
        cop = [(p, sec, n) for p, sec, n in d["polys"] if sec == "copper"]
        cop.sort(key=lambda t: -t[0].area)
        print(f" copper-section G36 polygons: n={len(cop)}; largest areas: "
              + ", ".join(f"{p.area:.1f}" for p, _s, _n in cop[:5]))
        for k, (p, sec, n) in enumerate(cop[:6]):
            dist = pt.distance(p)
            print(f"  G36#{k}: area={p.area:9.3f}mm2 bbox={tuple(round(v,3) for v in p.bounds)} "
                  f"verts={n} dist(center,poly)={fmt(dist)} contains_center={p.contains(pt)}")
        allcop = unary_union([p for p, _s, _n in cop]) if cop else None
        if allcop is not None:
            print(f"  UNION of all copper-section polygons: dist(center)={fmt(pt.distance(allcop))}, "
                  f"contains={allcop.contains(pt)}")
        # connectivity between the copper-section G36 polygons themselves
        if len(cop) > 1:
            big = cop[0][0]
            for k in range(1, len(cop)):
                p = cop[k][0]
                print(f"  connectivity G36#{k} vs G36#0(main): dist={fmt(p.distance(big))}, "
                      f"intersects={p.intersects(big)}, area#{k}={p.area:.3f}mm2")
        # do copper-section D01 tracks (net stitching) bridge the polygons?
        if len(cop) > 1:
            bridged = 0
            for t in d["tracks"]:
                if t["section"] not in ("copper", None):
                    continue
                tls = LineString([(t["x1"], t["y1"]), (t["x2"], t["y2"])]).buffer(t["width"]/2, resolution=8)
                if tls.intersects(cop[0][0]) and any(tls.intersects(cop[k][0]) for k in range(1, len(cop))):
                    bridged += 1
            print(f"  copper-section D01 tracks touching both main polygon and a secondary island: {bridged}")
        # G36 regions in other sections (thermal pad islands?)
        other = [(p, sec, n) for p, sec, n in d["polys"] if sec != "copper"]
        print(f" non-copper-section G36 polygons: n={len(other)}; sections="
              f"{dict(collections.Counter(s for _p,s,_n in other))}")
        for p, sec, n in other:
            if pt.distance(p) < 3.0:
                print(f"   near: sec={sec} area={p.area:.3f} bbox={tuple(round(v,3) for v in p.bounds)} "
                      f"dist={fmt(pt.distance(p))} contains={p.contains(pt)}")
        # D03 flash at the point
        hits = [f for f in d["flashes"] if math.hypot(f[0] - 38.608, f[1] + 24.130) < 0.01]
        print(f" D03 flashes within 0.01mm of center: {len(hits)}")
        for x, y, dd, sec, ln in hits:
            ap = d["ap"].get(dd)
            g = flash_geom(x, y, dd, d["ap"])
            print(f"   at ({fmt(x)},{fmt(y)}) D{dd}={ap} section={sec} line={ln} "
                  f"geom_area={g.area:.4f}mm2")
            if allcop is not None:
                inter = g.intersection(allcop)
                print(f"     flash∩copper_union area={inter.area:.6f}mm2; "
                      f"distance(flash,copper_union)={fmt(g.distance(allcop))}; "
                      f"intersects={g.intersects(allcop)}")
            # overlap with each of the copper polygons
            for k, (p, sec2, n) in enumerate(cop[:8]):
                gint = g.intersection(p).area
                if gint > 1e-9 or g.distance(p) < 0.5:
                    print(f"     flash∩G36#{k} area={gint:.6f}mm2; dist={fmt(g.distance(p))}")
        # D01 thermal spokes (D11 width) within 1.5 mm of the pad center
        spokes = []
        for t in d["tracks"]:
            ls = LineString([(t["x1"], t["y1"]), (t["x2"], t["y2"])])
            if ls.distance(pt) < 1.5:
                spokes.append((ls.distance(pt), t, ls))
        spokes.sort(key=lambda z: z[0])
        print(f" D01 segments ending/starting within 1.5mm of center: {len(spokes)}")
        for dist, t, ls in spokes[:8]:
            print(f"   line={t['line']} D{t['ap']}={d['ap'].get(t['ap'])} w={t['width']:.4f}mm "
                  f"section={t['section']} "
                  f"({fmt(t['x1'])},{fmt(t['y1'])})->({fmt(t['x2'])},{fmt(t['y2'])}) "
                  f"dist(center,seg)={fmt(dist)}")
        # thermal spokes: check whether their buffer touches main G36 copper
        if allcop is not None:
            thermal = [t for dist, t, ls in spokes if t["section"] == "copper"
                       and (abs(t["x1"] - 38.608) < 0.005 and abs(t["y1"] + 24.130) < 0.005
                            or abs(t["x2"] - 38.608) < 0.005 and abs(t["y2"] + 24.130) < 0.005)]
            print(f" thermal spokes (copper section, starting at pad center): {len(thermal)}")
            for t in thermal:
                ls = LineString([(t["x1"], t["y1"]), (t["x2"], t["y2"])])
                tb = ls.buffer(t["width"] / 2, resolution=32)
                ov = tb.intersection(allcop).area
                print(f"    line={t['line']} D{t['ap']} w={t['width']:.4f}mm "
                      f"end=({fmt(t['x2'])},{fmt(t['y2'])}) len={ls.length:.6f}mm "
                      f"dist(spoke-end,main copper)={fmt(Point(t['x2'],t['y2']).distance(allcop))} "
                      f"spoke-buffer∩copper={ov:.6f}mm2 intersects={tb.intersects(allcop)}")
        # drill hole check
        print(f"  (PTH pad flash = D13, diameter 1.8mm; via-in-pad through all layers)")


# ---------------------------------------------------------------- P2/P3
def analyze_bottom_pad(data, name, px, py):
    print("\n" + "=" * 78)
    print(f"{name}: Bottom SMD pad center ({px}, {py})")
    print("=" * 78)
    d = data["Bottom"]
    pt = Point(px, py)
    hits = [f for f in d["flashes"] if math.hypot(f[0] - px, f[1] - py) < 0.02]
    print(f" D03 flashes within 0.02mm: {len(hits)}")
    pad_geoms = []
    pad_center_exact = None
    for x, y, dd, sec, ln in hits:
        ap = d["ap"].get(dd)
        g = flash_geom(x, y, dd, d["ap"])
        pad_geoms.append(g)
        pad_center_exact = (x, y)
        print(f"   at ({fmt(x)},{fmt(y)}) D{dd}={ap} section={sec} line={ln} area={g.area:.4f}mm2")
    pad = unary_union(pad_geoms) if pad_geoms else None
    # all real via flashes (section='via'): D29/D30 circular Ø0.61mm
    vias = [(f[0], f[1], f[2], f[4]) for f in d["flashes"] if f[3] == "via"]
    print(f" total via-section flashes on Bottom: {len(vias)}; "
          f"apertures={dict(collections.Counter(v[2] for v in vias))} "
          f"({[(dd, d['ap'].get(dd)) for dd in sorted(set(v[2] for v in vias))]})")
    # D01 track segments (section='track') incident exactly on pad center
    inc = []
    for t in d["tracks"]:
        if t["section"] != "track":
            continue
        ls = LineString([(t["x1"], t["y1"]), (t["x2"], t["y2"])])
        if ls.distance(pt) < 0.005:
            inc.append((t, ls))
    print(f" D01 track-section segments incident on pad center: {len(inc)}")
    # BFS trace through track-section segments to find the terminal via
    track_segs = [t for t in d["tracks"] if t["section"] == "track"]
    visited_lines = set()
    frontier = [(px, py)]
    reached = []
    for _ in range(10):
        nxt = []
        for p in frontier:
            for t in track_segs:
                if t["line"] in visited_lines:
                    continue
                a, b = (t["x1"], t["y1"]), (t["x2"], t["y2"])
                if math.hypot(a[0] - p[0], a[1] - p[1]) < 0.005 or math.hypot(b[0] - p[0], b[1] - p[1]) < 0.005:
                    visited_lines.add(t["line"])
                    other = b if math.hypot(a[0] - p[0], a[1] - p[1]) < 0.005 else a
                    reached.append((t, p, other))
                    nxt.append(other)
        frontier = nxt
        if not frontier:
            break
    print(f" track chain from pad (BFS, {len(visited_lines)} segments):")
    for t, a, b in reached:
        print(f"   line={t['line']} D{t['ap']} aperture={d['ap'].get(t['ap'])} width={t['width']:.4f}mm "
              f"({fmt(a[0])},{fmt(a[1])})->({fmt(b[0])},{fmt(b[1])}) len={math.hypot(a[0]-b[0],a[1]-b[1]):.6f}mm")
    endpoints = [b for _t, _a, b in reached]
    total_len = sum(math.hypot(a[0]-b[0], a[1]-b[1]) for _t, a, b in reached)
    print(f" total track length pad->end = {total_len:.6f}mm")
    # terminal via
    terminal = None
    for v in vias:
        for ep in endpoints:
            if math.hypot(v[0] - ep[0], v[1] - ep[1]) < 0.005:
                terminal = v
    if terminal:
        vx, vy, vd, vsec = terminal
        vg = flash_geom(vx, vy, vd, d["ap"])
        print(f" TERMINAL VIA ({fmt(vx)},{fmt(vy)}) D{vd}={d['ap'].get(vd)} "
              f"section={vsec}; dist(pad center,via center)={math.hypot(vx-px,vy-py):.6f}mm; "
              f"dist(pad geom,via geom)={fmt(pad.distance(vg)) if pad else 'n/a'}; "
              f"pad∩via={pad.intersection(vg).area:.6f}mm2" if pad else "")
    else:
        print(" TERMINAL VIA: none found within 0.005mm of chain endpoints")
    # nearby via distances
    vd_sorted = sorted((math.hypot(v[0]-px, v[1]-py), v) for v in vias)[:5]
    print(" nearest 5 real vias to pad center:")
    for dist, v in vd_sorted:
        print(f"   ({fmt(v[0])},{fmt(v[1])}) D{v[2]}={d['ap'].get(v[2])} d={fmt(dist)}mm")
    return pad, terminal, inc, (endpoints, total_len)


def analyze_inner_coverage(data, name, px, py):
    print(f"\n--- Inner2/Inner4 coverage at {name} ({px},{py}) ---")
    pt = Point(px, py)
    for layer in ("Inner2", "Inner4"):
        d = data[layer]
        cop = [(p, sec, n) for p, sec, n in d["polys"] if sec == "copper"]
        cop.sort(key=lambda q: -q[0].area)
        allcop = unary_union([p for p, _s, _n in cop]) if cop else None
        print(f" {layer}: copper G36 n={len(cop)}, union dist(center)={fmt(pt.distance(allcop)) if allcop else 'n/a'}, "
              f"contains={allcop.contains(pt) if allcop else 'n/a'}")
        for k, (p, sec, n) in enumerate(cop[:4]):
            print(f"    G36#{k}: area={p.area:.1f} dist={fmt(pt.distance(p))} contains={p.contains(pt)}")
        # D03 flashes at this position
        hits = [f for f in d["flashes"] if math.hypot(f[0] - px, f[1] - py) < 0.02]
        print(f"    D03 flashes within 0.02mm: {[(f[2], f[3]) for f in hits]}")
        # nearest via-section flash on this layer
        vias = [f for f in d["flashes"] if f[3] == "via"]
        vd = sorted((math.hypot(f[0]-px, f[1]-py), f) for f in vias)[:3]
        for dist, f in vd:
            print(f"    nearest via flash ({fmt(f[0])},{fmt(f[1])}) D{f[2]} d={fmt(dist)}")


# ---------------------------------------------------------------- via island check
def check_via_island(data, name, via):
    """Check thermal connection of the real via to Inner2/Inner4 planes."""
    if via is None:
        return
    vx, vy, vd, vsec = via
    print(f"\n--- Via-to-plane check for {name} terminal via ({fmt(vx)},{fmt(vy)}) ---")
    for layer in ("Inner2", "Inner4"):
        d = data[layer]
        cop = [p for p, sec, _n in d["polys"] if sec == "copper"]
        allcop = unary_union(cop) if cop else None
        vg = flash_geom(vx, vy, vd, d["ap"])
        pt = Point(vx, vy)
        print(f" {layer} (aperture D{vd}={d['ap'].get(vd)}):")
        print(f"   dist(via center, main G36 copper)={fmt(pt.distance(allcop)) if allcop else 'n/a'}, "
              f"contains(via center)={allcop.contains(pt) if allcop else 'n/a'}")
        print(f"   dist(via flash, main G36 copper)={fmt(vg.distance(allcop)) if allcop else 'n/a'}, "
              f"via flash ∩ main copper area={vg.intersection(allcop).area:.6f}mm2")
        # thermal spokes: D01 segments starting at via center in 'track' section
        spokes = []
        for t in d["tracks"]:
            if t["section"] != "track":
                continue
            ls = LineString([(t["x1"], t["y1"]), (t["x2"], t["y2"])])
            if ls.distance(pt) < 0.005:
                tb = ls.buffer(t["width"] / 2, resolution=16)
                over = tb.intersection(allcop).area if allcop else 0
                spokes.append((t, ls, over))
        print(f"   D01 track-section spokes at via center: {len(spokes)}")
        for t, ls, over in spokes[:6]:
            print(f"      line={t['line']} D{t['ap']}={d['ap'].get(t['ap'])} w={t['width']:.4f}mm "
                  f"({fmt(t['x1'])},{fmt(t['y1'])})->({fmt(t['x2'])},{fmt(t['y2'])}) "
                  f"len={ls.length:.4f}mm; spoke-buffer∩main copper={over:.6f}mm2")
        # copper ring coverage around via
        ring = Point(vx, vy).buffer(1.2).difference(Point(vx, vy).buffer(0.305))
        cov = allcop.intersection(ring).area / ring.area if allcop else 0
        print(f"   copper coverage in 0.305-1.2mm ring around via = {cov:.3f}")


def main():
    data = load_data()
    for layer in ("Inner1", "Inner3", "Inner2", "Inner4", "Bottom"):
        section_summary(data, layer)
    analyze_p1(data)
    for name, px, py in [("R2029_1", 84.098, -21.510), ("R2031_1", 84.098, -18.411)]:
        pad, via, inc, extra = analyze_bottom_pad(data, name, px, py)
        analyze_inner_coverage(data, name, px, py)
        check_via_island(data, name, via)


if __name__ == "__main__":
    main()
