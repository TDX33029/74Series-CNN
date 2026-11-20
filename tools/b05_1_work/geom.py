import json, itertools, math
from functools import lru_cache

COMPS = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\b05_1_work\all_comps_pads.json', encoding='utf-8'))
BY = {c['d']: c for c in COMPS}

BOARD_W, BOARD_H = 3937.0079, 3228.3465
YMIN, YMAX = -BOARD_H, 0.0
EDGE = 11.8
GAP_ROW = 80.0
PAD_COL_MIN = 6.0

def chip_geo(des):
    c = BY[des]
    pins = c['pins']
    xs = [p['x'] - c['x'] for p in pins]
    ys = [p['y'] - c['y'] for p in pins]
    L = (max(xs) - min(xs)) / 2.0
    W = (max(ys) - min(ys)) / 2.0
    # pad dims: [type, w, h, (rot)]
    hh = max(p['pad'][1] for p in pins) / 2.0   # horizontal half after rot90 (shape not rotated)
    vh = max(p['pad'][2] for p in pins) / 2.0   # vertical half
    return dict(des=des, L=L, W=W, hh=hh, vh=vh, npins=len(pins), fp=c['fp'])

GEO = {c['d']: chip_geo(c['d']) for c in COMPS if c['d'].startswith('U')}

def col_span(chips):
    """span from top chip centre to bottom chip centre, chips given top->bottom"""
    s = 0.0
    for a, b in zip(chips, chips[1:]):
        s += GEO[a]['L'] + GEO[b]['L'] + GAP_ROW
    return s

def col_avail(chips):
    top, bot = chips[0], chips[-1]
    return BOARD_H - (GEO[top]['L'] + GEO[top]['vh'] + EDGE) - (GEO[bot]['L'] + GEO[bot]['vh'] + EDGE)

def feasible(chips):
    return col_span(chips) <= col_avail(chips) - 8

if __name__ == '__main__':
    import sys
    for d in sorted(GEO):
        g = GEO[d]
        print(f"{d:7s} L={g['L']:6.2f} W={g['W']:7.3f} hh={g['hh']:6.2f} vh={g['vh']:6.2f} n={g['npins']:2d}")
