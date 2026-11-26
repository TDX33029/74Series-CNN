import sys, math
sys.path.insert(0, 'D:/Document/tempPrj/74Series-CNN/BRD-Cache/B02/analysis')
import arbitrate_geo as ag
from shapely.geometry import Point
from shapely.ops import unary_union

data = ag.load_data()
MIL = 0.0254

def copper_geom(layer):
    d = data[layer]
    cop = [p for p, sec, n in d['polys'] if sec == 'copper']
    if not cop:
        cop = [p for p, sec, n in d['polys']]
    return unary_union(cop)

GEOM = {}
for lyr in ['Inner1','Inner2','Inner3','Inner4','Top','Bottom']:
    GEOM[lyr] = copper_geom(lyr)
    print(f'{lyr}: copper geom area={GEOM[lyr].area:.1f} mm2')

LAYER_MAP = {'+5V':['Inner1','Inner3'], '+VLED':['Inner2','Inner4'], 'GND':['Top','Bottom']}

# validate with known existing vias (mm)
print('\n=== validation: existing vias ===')
for lyr,pts in [('Inner2',[(84.098,-77.978)]),('Inner1',[(90.551,-80.387)]),('Top',[(1.27,-77.85)])]:
    for p in pts:
        print(f'  {lyr} {p}: d={GEOM[lyr].distance(Point(p)):.3f}mm covers={GEOM[lyr].covers(Point(p))}')

cands = [
    ('+VLED','R2001_dup', 3321.0, -2940.8),
    ('+VLED','neck_above', 3311.0, -1577.6),
    ('+VLED','neck_below', 3311.0, -1477.6),
    ('+5V','U2002_stitch', 1520.0, -950.0),
    ('+5V','mid_stitch', 2000.0, -1990.0),
    ('GND','RP1_1_near', 3495.0, -3164.9),
    ('GND','Qcol_top', 3559.4, -431.5),
    ('GND','Qcol_bot', 3559.4, -2993.5),
]
print('\n=== candidate coverage on target layers (pad r=0.305mm) ===')
for net,name,xm,ym in cands:
    x,y = xm*MIL, ym*MIL
    pt = Point(x,y)
    res=[]
    for lyr in LAYER_MAP[net]:
        g=GEOM[lyr]; d=g.distance(pt)
        cov = g.covers(pt) or d<=0.305
        res.append(f'{lyr}:{"COVER" if cov else "NO"} d={d:.3f}')
    print(f'  {net:<7} {name:<14} ({x:7.3f},{y:8.3f})mm  {" ".join(res)}')
