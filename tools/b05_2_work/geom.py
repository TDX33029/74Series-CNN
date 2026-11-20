import json, math
COMPS = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\b05_2_work\s01_pads.json', encoding='utf-8'))['comps']
BY = {c['d']: c for c in COMPS}
BOARD_W, BOARD_H = 3937.0079, 3228.3465
EDGE = 11.8

def geo(des):
    """Geometry at rot=90: L = half length (y), W = half width (x), hh/vh = pad half extents."""
    c = BY[des]; pins = c['pins']
    xs = [p['x'] for p in pins]; ys = [p['y'] for p in pins]
    gw = max(xs) - min(xs); gh = max(ys) - min(ys)
    L = max(gw, gh) / 2.0
    W = min(gw, gh) / 2.0
    # conservative: pad extent per axis = max dimension (pad shape may not rotate)
    hh = max(max(p['pad'][1], p['pad'][2]) for p in pins) / 2.0
    vh = hh
    return dict(des=des, L=L, W=W, hh=hh, vh=vh, fw=gw, fh=gh, npins=len(pins), fp=c['fp'])

GEO = {d: geo(d) for d in BY if d.startswith('U')}
