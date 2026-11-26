"""Inspect inner-layer Gerber geometry near power vias/pads for thermal relief.

Usage: python -I thermal_pad_audit.py <gerber_dir>
"""
import sys, os, re, collections

BASE = sys.argv[1]
LAYERS = ['Gerber_InnerLayer1.G1', 'Gerber_InnerLayer2.G2',
          'Gerber_InnerLayer3.G3', 'Gerber_InnerLayer4.G4',
          'Gerber_TopLayer.GTL', 'Gerber_BottomLayer.GBL']

# Targets: (x,y) in mm of interest
TARGETS = [
    (84.098, -43.688),  # +VLED via nearest R2015
    (84.098, -77.978),  # +VLED via near R2035
    (90.551, -80.387),  # via near RP1_2 (+5V)
    (3.811, -80.391),   # J20101_1 +VLED entry
    (3.811, -75.311),   # J20101_5 +5V entry
    (1.269, -77.849),   # J20101_4 GND
    (95.834, -80.387),  # LEDP1_1 GND
    (71.746, -64.630),  # U2011_14 +5V
    (55.248, -41.745),  # U2007_16 +5V
]


def parse_gerber(path):
    ap = {}          # aperture id -> (type, param)
    flashes = []     # (x,y,aperture,line)
    draws = []       # (x1,y1,x2,y2,aperture,line)
    regions = []     # list of points; bbox
    cur_ap = None
    cur = None
    px = py = None
    with open(path, encoding='utf-8', errors='replace') as f:
        for ln, line in enumerate(f, 1):
            s = line.strip()
            m = re.match(r'%ADD(\d+)([A-Z])([\d.X]+)\*%', s)
            if m:
                ap[int(m.group(1))] = (m.group(2), m.group(3))
                continue
            m = re.match(r'%AD(D\d+)', s)
            if m:
                pass
            if s.startswith('G36'):
                cur = []
                continue
            if s.startswith('G37'):
                if cur and len(cur) >= 3:
                    xs = [p[0] for p in cur]; ys = [p[1] for p in cur]
                    regions.append((min(xs), min(ys), max(xs), max(ys), len(cur)))
                cur = None
                continue
            m = re.search(r'D(\d+)\*', s)
            d = int(m.group(1)) if m else None
            mc = re.search(r'X(-?\d+)Y(-?\d+)', s)
            if not mc:
                ma = re.match(r'D(\d{2,})\*', s)
                if ma:
                    cur_ap = int(ma.group(1))
                continue
            x, y = int(mc.group(1))/1e5, int(mc.group(2))/1e5
            if cur is not None:
                cur.append((x, y))
            if d == 3:
                flashes.append((x, y, cur_ap, ln))
            elif d == 2:
                px, py = x, y
            elif d == 1 and px is not None:
                draws.append((px, py, x, y, cur_ap, ln))
                px, py = x, y
    return ap, flashes, draws, regions


def near(flashes, tx, ty, r):
    return [f for f in flashes if abs(f[0]-tx) <= r and abs(f[1]-ty) <= r]


def containing(regions, tx, ty):
    return [rg for rg in regions if rg[0] <= tx <= rg[2] and rg[1] <= ty <= rg[3]]


def main():
    data = {}
    for name in LAYERS:
        data[name] = parse_gerber(os.path.join(BASE, name))

    for name in LAYERS:
        ap, fl, dr, rg = data[name]
        print(f'=== {name} ===')
        print(f'  apertures={len(ap)} flashes={len(fl)} draws={len(dr)} regions={len(rg)}')
        # largest apertures
        big = [(k, v) for k, v in ap.items() if v[0] in ('C', 'R', 'O')]
        print('  sample apertures:', sorted(big)[:20])
    print()

    for tx, ty in TARGETS:
        print(f'===== TARGET ({tx:.3f}, {ty:.3f}) =====')
        for name in LAYERS:
            ap, fl, dr, rg = data[name]
            nf = near(fl, tx, ty, 1.5)
            nrg = containing(rg, tx, ty)
            nd = [d for d in dr if min(d[0], d[2]) - 0.1 <= tx <= max(d[0], d[2]) + 0.1
                  and min(d[1], d[3]) - 0.1 <= ty <= max(d[1], d[3]) + 0.1]
            if nf or nrg or nd:
                print(f'  {name}: flashes={len(nf)} regions_containing={len(nrg)} draws_near={len(nd)}')
                for x, y, a, ln in nf[:20]:
                    print(f'    flash ({x:.3f},{y:.3f}) ap={a} {ap.get(a)} line={ln}')
                for r in nrg[:5]:
                    print(f'    region bbox=({r[0]:.2f},{r[1]:.2f})-({r[2]:.2f},{r[3]:.2f}) pts={r[4]}')
                for d in nd[:8]:
                    print(f'    draw ({d[0]:.3f},{d[1]:.3f})-({d[2]:.3f},{d[3]:.3f}) ap={d[4]} {ap.get(d[4])} line={d[5]}')
        print()


if __name__ == '__main__':
    main()
