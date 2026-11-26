"""B02 PCB copper geometry audit: parse Gerber, rasterize copper, find bottlenecks,
classify traces/vias/pads, check power pin connectivity against flying-probe data.
Run with python -I.  Writes JSON results to stdout (or a file given by --out).
"""
import sys, re, json, math, collections, argparse, os

AP = argparse.ArgumentParser()
AP.add_argument("--gerber-dir", required=True)
AP.add_argument("--probe", required=True)
AP.add_argument("--out", required=True)
AP.add_argument("--res", type=float, default=0.05, help="mm per pixel")
args = AP.parse_args()

GDIR = args.gerber_dir
RES = args.res

LAYERS = {
    "Top": "Gerber_TopLayer.GTL",
    "Inner1": "Gerber_InnerLayer1.G1",
    "Inner2": "Gerber_InnerLayer2.G2",
    "Inner3": "Gerber_InnerLayer3.G3",
    "Inner4": "Gerber_InnerLayer4.G4",
    "Bottom": "Gerber_BottomLayer.GBL",
}

# ---------- Gerber parser ----------

def parse_apertures(lines):
    aps = {}
    for l in lines:
        m = re.match(r"%ADD(\d+)([A-Z])([^%]*)%", l.strip())
        if not m:
            continue
        num, shape, params = m.group(1), m.group(2), m.group(3).rstrip("*")
        vals = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+", params)]
        aps[num] = (shape, vals)
    return aps

def arc_points(x0, y0, x1, y1, i, j, ccw):
    """Flatten a G02/G03 arc (I,J = center offsets from start) into line segments."""
    cx, cy = x0 + i, y0 + j
    r = math.hypot(x0 - cx, y0 - cy)
    a0 = math.atan2(y0 - cy, x0 - cx)
    a1 = math.atan2(y1 - cy, x1 - cx)
    if ccw:
        while a1 <= a0:
            a1 += 2 * math.pi
    else:
        while a1 >= a0:
            a1 -= 2 * math.pi
    span = abs(a1 - a0)
    n = max(2, int(math.ceil(span * r / 0.05)))
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / n),
             cy + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(1, n + 1)]

def parse_gerber(path):
    lines = open(path, "r", encoding="utf-8", errors="replace").read().splitlines()
    aps = parse_apertures(lines)
    regions = []          # list of polygon point lists
    strokes = []          # (x0,y0,x1,y1,aperture_num)
    flashes = []          # (x,y,aperture_num)
    cur_region = None
    cur_ap = None
    x = y = 0.0
    op = 1                # 1 = linear, 2 = cw arc, 3 = ccw arc
    region_ap = None
    for l in lines:
        l = l.strip()
        if not l or l.startswith("G04"):
            continue
        if l.startswith("%ADD"):
            continue
        m = re.match(r"%FSLAX(\d)(\d)Y(\d)(\d)%", l)
        if m:
            continue
        m = re.match(r"G54D(\d+)\*", l)
        if m:
            cur_ap = m.group(1)
            continue
        m = re.match(r"D(\d+)\*", l)
        if m:
            cur_ap = m.group(1)
            continue
        if l.startswith("G36"):
            cur_region = []
            continue
        if l.startswith("G37"):
            if cur_region and len(cur_region) >= 3:
                regions.append(cur_region)
            cur_region = None
            continue
        m = re.match(r"G(0[123])", l)
        if m:
            op = int(m.group(1)[1])
        m = re.fullmatch(r"(?:G0[123])?X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])\*", l)
        if not m:
            # other lines (G75, %MOMM%, etc.) ignored
            continue
        nx, ny = int(m.group(1)) / 1e5, int(m.group(2)) / 1e5
        ii = int(m.group(3)) / 1e5 if m.group(3) else 0.0
        jj = int(m.group(4)) / 1e5 if m.group(4) else 0.0
        d = int(m.group(5))
        if cur_region is not None:
            if d == 2:
                cur_region.append((nx, ny))
            elif d == 1:
                if op in (2, 3):
                    for p in arc_points(x, y, nx, ny, ii, jj, op == 3):
                        cur_region.append(p)
                else:
                    cur_region.append((nx, ny))
            x, y = nx, ny
            continue
        if d == 2:
            x, y = nx, ny
        elif d == 3:
            flashes.append((nx, ny, cur_ap))
            x, y = nx, ny
        elif d == 1:
            if op in (2, 3):
                pts = arc_points(x, y, nx, ny, ii, jj, op == 3)
            else:
                pts = [(nx, ny)]
            for p in pts:
                strokes.append((x, y, p[0], p[1], cur_ap))
            x, y = nx, ny
    return dict(aps=aps, regions=regions, strokes=strokes, flashes=flashes)

DATA = {}
for name, fn in LAYERS.items():
    DATA[name] = parse_gerber(os.path.join(GDIR, fn))

# ---------- rasterization ----------
import numpy as np
import cv2

X0, X1, Y0, Y1 = 0.0, 99.999, -81.999, 0.0   # board bbox with margin
W = int(round((X1 - X0) / RES)) + 1
H = int(round((Y1 - Y0) / RES)) + 1

def to_px(pt):
    return (int(round((pt[0] - X0) / RES)), int(round((pt[1] - Y0) / RES)))

def aperture_radius(ap):
    shape, vals = ap
    if shape == "C":
        return vals[0] / 2
    return max(vals) / 2

def rasterize(name, include_strokes=None):
    d = DATA[name]
    mask = np.zeros((H, W), np.uint8)
    # regions
    for poly in d["regions"]:
        pts = np.array([to_px(p) for p in poly], np.int32)
        if len(pts) >= 3:
            cv2.fillPoly(mask, [pts], 1, lineType=cv2.LINE_8)
    # strokes
    for (x0, y0, x1, y1, apn) in d["strokes"]:
        if include_strokes is not None and not include_strokes(apn):
            continue
        r = aperture_radius(d["aps"][apn])
        p0, p1 = to_px((x0, y0)), to_px((x1, y1))
        cv2.line(mask, p0, p1, 1, max(1, int(round(2 * r / RES))), lineType=cv2.LINE_8)
    # flashes
    for (fx, fy, apn) in d["flashes"]:
        shape, vals = d["aps"][apn]
        c = to_px((fx, fy))
        if shape == "C":
            cv2.circle(mask, c, max(1, int(round(vals[0] / 2 / RES))), 1, -1)
        elif shape == "R":
            w = int(round(vals[0] / RES)); h = int(round(vals[1] / RES))
            cv2.rectangle(mask, (c[0]-w//2, c[1]-h//2), (c[0]+w//2, c[1]+h//2), 1, -1)
        else:  # obround approximated by circle of max dimension (conservative)
            cv2.circle(mask, c, max(1, int(round(max(vals) / 2 / RES))), 1, -1)
    return mask

MASKS = {n: rasterize(n) for n in LAYERS}

def mm_of(pixel):
    return (X0 + pixel[0] * RES, Y0 + pixel[1] * RES)

# ---------- gap analysis ----------
result = dict(meta=dict(res=RES, grid=[W, H], origin=[X0, Y0]),
              layers={}, alignment={}, traces={}, connectivity={}, islands={})

for name, fn in LAYERS.items():
    d = DATA[name]
    ext = collections.Counter()
    for st in d["strokes"]:
        ext[st[4]] += 1
    fex = collections.Counter(f[2] for f in d["flashes"])
    result["layers"][name] = dict(
        regions=len(d["regions"]),
        strokes=len(d["strokes"]),
        flashes=len(d["flashes"]),
        stroke_apertures={("D"+k): dict(width_mm=(d["aps"][k][1][0] if d["aps"][k][0]=="C" else d["aps"][k][1]),
                                        count=v) for k, v in ext.items()},
        flash_apertures={("D"+k): v for k, v in fex.items()},
        copper_area_mm2=float(MASKS[name].sum() * RES * RES),
        region_areas=[round(abs(sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(poly, poly[1:]+poly[:1])))/2/1e10, 2)
                      for poly in d["regions"]],
    )

# ---------- flying probe alignment ----------
probe = json.load(open(args.probe, encoding="utf-8", errors="replace"))
rows = probe["pins"]["rows"]
fi = {n: i for i, n in enumerate(probe["pins"]["fields"])}
power = {"+5V": [], "+VLED": [], "GND": []}
allpins = []
for r in rows:
    net = r[fi["NET_NAME"]]
    if net in power:
        rec = dict(pin=r[fi["PIN_NAME"]], net=net, layer=r[fi["LAYER"]],
                   x_mil=r[fi["PIN_X"]], y_mil=r[fi["PIN_Y"]],
                   x_mm=r[fi["PIN_X"]] * 0.0254, y_mm=r[fi["PIN_Y"]] * 0.0254,
                   shape=r[fi["PAD_SHAPE"]], sx=r[fi["PAD_SIZEX"]]*0.0254,
                   sy=r[fi["PAD_SIZEY"]]*0.0254, hole=r[fi["HOLE_SIZE"]]*0.0254)
        power[net].append(rec)
        allpins.append(rec)

# verify J20101 pin1 & pin2 pad flashes in Gerber near converted coords
align = []
for rec in allpins[:12]:
    if not rec["pin"].startswith("J20101"):
        continue
    best = None
    for (fx, fy, apn) in DATA["Top"]["flashes"]:
        dist = math.hypot(fx - rec["x_mm"], fy - rec["y_mm"])
        if best is None or dist < best[0]:
            best = (dist, fx, fy, apn)
    align.append(dict(pin=rec["pin"], probe_mm=[round(rec["x_mm"], 4), round(rec["y_mm"], 4)],
                      nearest_gerber_flash=[round(best[1], 4), round(best[2], 4)],
                      delta_mm=round(best[0], 4)))
result["alignment"]["J20101"] = align

# ---------- connectivity: sample copper coverage around each power pin ----------
def coverage(mask, x, y, radius_mm=0.6):
    px, py = to_px((x, y))
    rr = max(1, int(radius_mm / RES))
    sub = mask[max(0,py-rr):min(H,py+rr+1), max(0,px-rr):min(W,px+rr+1)]
    return float(sub.mean()) if sub.size else 0.0

def nearest_copper(mask, x, y, max_mm=3.0):
    px, py = to_px((x, y))
    rr = int(max_mm / RES)
    x0, x1 = max(0, px-rr), min(W, px+rr+1)
    y0, y1 = max(0, py-rr), min(H, py+rr+1)
    sub = mask[y0:y1, x0:x1]
    ys, xs = np.nonzero(sub)
    if not len(xs):
        return None
    ds = np.hypot((x0+xs)*RES+X0-x, (y0+ys)*RES+Y0-y)
    k = int(np.argmin(ds))
    return round(float(ds[k]), 3)

for net, recs in power.items():
    out = []
    for rec in recs:
        cov = {n: round(coverage(MASKS[n], rec["x_mm"], rec["y_mm"]), 3) for n in LAYERS}
        near = {n: nearest_copper(MASKS[n], rec["x_mm"], rec["y_mm"]) for n in LAYERS}
        covered = [n for n in LAYERS if cov[n] > 0.25]
        if not covered:
            covered = [n for n in LAYERS if near[n] is not None and near[n] < rec["hole"]/2 + 0.5]
        rec2 = dict(rec)
        rec2["cov"] = cov
        rec2["near"] = near
        rec2["covered_layers"] = covered
        out.append(rec2)
    result["connectivity"][net] = out

# ---------- isolated copper islands on inner layers ----------
for name in ["Inner1", "Inner2", "Inner3", "Inner4", "Top", "Bottom"]:
    mask = MASKS[name].copy()
    nlab, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
    areas = sorted([float(s[4]) * RES * RES for s in stats[1:]], reverse=True)
    if len(areas) > 1:
        small = [a for a in areas[1:] if a < 50]
        result["islands"][name] = dict(components=len(areas), top_areas=[round(a,2) for a in areas[:10]],
                                       small_components=len(small), small_total_mm2=round(sum(small), 2))

np.save(os.path.join(os.path.dirname(args.out), "_masks.npy"),
        np.stack([MASKS[n] for n in LAYERS]))
json.dump(result, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("Wrote", args.out)
print("grid", W, H, "res", RES)
for name in LAYERS:
    print(name, "regions", result["layers"][name]["regions"], "strokes", result["layers"][name]["strokes"],
          "flashes", result["layers"][name]["flashes"], "area", round(result["layers"][name]["copper_area_mm2"],1))
