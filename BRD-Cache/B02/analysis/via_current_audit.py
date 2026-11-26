"""B02 via / thermal-pad current-carrying audit.

Usage: python -I via_current_audit.py <gerber_dir>
Reads Excellon drills and FlyingProbeTesting.json. Prints statistics.
"""
import sys, os, re, json, math, collections

BASE = sys.argv[1]
MIL = 0.0254


def parse_drill(path):
    tools = {}
    holes = []          # (x_mm, y_mm, diameter_mm, tool, line_no)
    cur_tool = None
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for ln, line in enumerate(f, 1):
            s = line.strip()
            m = re.match(r'^T(\d+)C([0-9.]+)', s)
            if m:
                tools[int(m.group(1))] = float(m.group(2))
                continue
            m = re.match(r'^T(\d+)\s*$', s)
            if m:
                cur_tool = int(m.group(1))
                continue
            m = re.match(r'^X(-?[0-9.]+)Y(-?[0-9.]+)', s)
            if m and cur_tool is not None:
                x, y = float(m.group(1)), float(m.group(2))
                holes.append((x, y, tools[cur_tool], cur_tool, ln))
    return tools, holes


def load_pins(path):
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        d = json.load(f)
    p = d['pins']
    fi = {n: i for i, n in enumerate(p['fields'])}
    rows = []
    for r in p['rows']:
        rows.append({
            'pin': r[fi['PIN_NAME']],
            'x': r[fi['PIN_X']] * MIL, 'y': r[fi['PIN_Y']] * MIL,
            'xmil': r[fi['PIN_X']], 'ymil': r[fi['PIN_Y']],
            'layer': r[fi['LAYER']], 'ptype': r[fi['PIN_TYPE']],
            'net': r[fi['NET_NAME']], 'shape': r[fi['PAD_SHAPE']],
            'sx': r[fi['PAD_SIZEX']] * MIL, 'sy': r[fi['PAD_SIZEY']] * MIL,
            'hole': r[fi['HOLE_SIZE']] * MIL,
        })
    return d, rows


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def cluster_x(holes, tol=0.05):
    """Group hole x values into columns."""
    xs = sorted(set(round(h[0], 3) for h in holes))
    cols = []
    for x in xs:
        if cols and x - cols[-1][-1] <= tol:
            cols[-1].append(x)
        else:
            cols.append([x])
    return [(sum(c) / len(c), len(c)) for c in cols]


def main():
    viafile = os.path.join(BASE, 'Drill_PTH_Through_Via.DRL')
    pthfile = os.path.join(BASE, 'Drill_PTH_Through.DRL')
    fpfile = os.path.join(BASE, 'FlyingProbeTesting.json')

    vt, vh = parse_drill(viafile)
    pt, ph = parse_drill(pthfile)
    d, pins = load_pins(fpfile)

    print('=== DRILL TOOL TABLE ===')
    print('Via file tools:', vt)
    print('PTH file tools:', pt)
    print()

    print('=== HOLE COUNTS BY TOOL ===')
    for name, tools, holes in [('Via', vt, vh), ('PTH', pt, ph)]:
        cnt = collections.Counter(h[3] for h in holes)
        print(f'{name}: total={len(holes)}')
        for t in sorted(tools):
            sub = [h for h in holes if h[3] == t]
            if not sub:
                continue
            xr = (min(h[0] for h in sub), max(h[0] for h in sub))
            yr = (min(h[1] for h in sub), max(h[1] for h in sub))
            print(f'  T{t:02d} d={tools[t]:.5f}mm n={len(sub):3d} X=[{xr[0]:.2f},{xr[1]:.2f}] Y=[{yr[0]:.2f},{yr[1]:.2f}]')
    print()

    print('=== VIA (0.305) COORDINATE CLUSTERS ===')
    for tool in sorted(vt):
        sub = [h for h in vh if h[3] == tool]
        cols = cluster_x(sub, 0.1)
        print(f'  T{tool:02d} d={vt[tool]}: {len(cols)} x-columns:')
        for xc, n in cols:
            ys = sorted(round(h[1], 3) for h in sub if abs(h[0] - xc) < 0.1)
            print(f'    X~{xc:8.3f} n={n:2d} Y from {ys[0]:8.3f} to {ys[-1]:8.3f}')
    print()

    print('=== POWER PIN COORDINATES (mm) ===')
    for net in ['+VLED', '+5V', 'GND']:
        rs = [r for r in pins if r['net'] == net]
        print(f'\n--- {net}: {len(rs)} pins ---')
        print('  hole sizes (mm):', dict(collections.Counter(round(r['hole'], 3) for r in rs)))
        print('  pad sizes (mm):', dict(collections.Counter((round(r['sx'], 2), round(r['sy'], 2)) for r in rs).most_common(8)))
        for r in sorted(rs, key=lambda r: (r['y'], r['x'])):
            print(f"    {r['pin']:16s} L={r['layer']} {r['ptype']:4s} ({r['x']:8.3f},{r['y']:8.3f})mm "
                  f"({r['xmil']:9.2f},{r['ymil']:9.2f})mil pad={r['sx']:.2f}x{r['sy']:.2f} hole={r['hole']:.3f}")
    print()

    # Nearest-via matching: use via holes only, plus all PTH holes for comparison
    print('=== NEAREST DRILL HOLE TO EACH POWER PAD ===')
    all_holes = ph   # PTH file includes everything
    for net in ['+VLED', '+5V', 'GND']:
        rs = [r for r in pins if r['net'] == net]
        print(f'\n--- {net} ---')
        for r in sorted(rs, key=lambda r: (r['y'], r['x'])):
            pos = (r['x'], r['y'])
            near = sorted(((dist(pos, (h[0], h[1])), h) for h in all_holes), key=lambda t: t[0])[:3]
            txt = ' | '.join(f"d={dd:.3f} T{t:02d} d{dia:.3f}@({h[0]:.3f},{h[1]:.3f})" for dd, h in near for t in [h[3], ] for dia in [h[2], ])
            print(f"    {r['pin']:16s} ({r['x']:7.3f},{r['y']:8.3f}) -> {txt}")
    print()

    # Count vias within radius of any power pad
    print('=== POWER-NET VIA COUNT (via-hole within radius of power pad) ===')
    vias = vh
    for net in ['+VLED', '+5V', 'GND']:
        rs = [r for r in pins if r['net'] == net]
        print(f'\n--- {net} ---')
        for radius in [0.5, 1.0, 1.5, 2.0]:
            pairs = []
            for r in rs:
                for h in vias:
                    dd = dist((r['x'], r['y']), (h[0], h[1]))
                    if dd <= radius:
                        pairs.append((r['pin'], h, dd))
            uv = set((round(h[0], 3), round(h[1], 3)) for _, h, _ in pairs)
            up = set(p for p, _, _ in pairs)
            print(f'  radius {radius:.1f}mm: matched vias={len(uv):3d} matched pins={len(up):3d} pairs={len(pairs):3d}')
        # list vias within 1mm
        pairs = []
        for r in rs:
            for h in vias:
                dd = dist((r['x'], r['y']), (h[0], h[1]))
                if dd <= 1.0:
                    pairs.append((r['pin'], h, dd))
        uv = collections.defaultdict(list)
        for p, h, dd in pairs:
            uv[(round(h[0], 3), round(h[1], 3))].append((p, round(dd, 3)))
        for k in sorted(uv):
            print(f'    via@({k[0]:8.3f},{k[1]:8.3f}) <- {uv[k]}')
    print()

    # PCB outline bbox
    print('=== BOARD OUTLINE BBOX ===')
    out = os.path.join(BASE, 'Gerber_BoardOutlineLayer.GKO')
    xs, ys = [], []
    with open(out, encoding='utf-8', errors='replace') as f:
        for line in f:
            m = re.search(r'X(-?\d+)Y(-?\d+)', line)
            if m:
                xs.append(int(m.group(1)) / 1e5)
                ys.append(int(m.group(2)) / 1e5)
    if xs:
        print(f'  X=[{min(xs):.3f},{max(xs):.3f}] Y=[{min(ys):.3f},{max(ys):.3f}] size={max(xs)-min(xs):.2f}x{max(ys)-min(ys):.2f} mm')


if __name__ == '__main__':
    main()
