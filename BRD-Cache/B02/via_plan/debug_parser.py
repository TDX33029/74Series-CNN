import json, math
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

d = json.load(open('board_before.json', encoding='utf-8'))
POURED = {po['layer']: po for po in d['copper']['poured']}

# Test with a simpler, robust arc flattening. The source token stream for a contour:
# [x0,y0, 'L', x1,y1, 'ARC', sweep, x2,y2, ...]
# 'ARC' sweep is signed degrees; endpoint given. Need center from chord+sweep.

def arc_points(x0,y0,sweep,x1,y1,maxchord=8):
    mx,my=(x0+x1)/2,(y0+y1)/2
    dx,dy=x1-x0,y1-y0; chord=math.hypot(dx,dy)
    a=math.radians(abs(sweep))/2
    if chord<1e-6 or abs(math.sin(a))<1e-9:
        return []
    r=chord/(2*math.sin(a))
    h=math.sqrt(max(0,r*r-(chord/2)**2))
    ux,uy=-dy/chord,dx/chord
    cands=[(mx+ux*h,my+uy*h),(mx-ux*h,my-uy*h)]
    def sweep_ccw(c):
        a0=math.atan2(y0-c[1],x0-c[0]); a1=math.atan2(y1-c[1],x1-c[0])
        da=a1-a0
        while da<=-math.pi: da+=2*math.pi
        while da>math.pi: da-=2*math.pi
        # adjust to match sweep sign/magnitude
        target=math.radians(sweep)
        # try da, da±2pi
        best=da
        for k in (-2,-1,0,1,2):
            cand=da+2*math.pi*k
            if abs(cand-target)<abs(best-target): best=cand
        return best
    c=min(cands,key=lambda c:abs(sweep_ccw(c)-math.radians(sweep)))
    span=sweep_ccw(c)
    a0=math.atan2(y0-c[1],x0-c[0])
    n=max(2,int(abs(span)*r/maxchord)+1)
    return [(c[0]+r*math.cos(a0+span*k/n), c[1]+r*math.sin(a0+span*k/n)) for k in range(1,n)]

def contour_poly(contour):
    if not isinstance(contour,list) or len(contour)<4: return None
    pts=[(contour[0],contour[1])]; i=2; cx,cy=contour[0],contour[1]
    while i<len(contour):
        t=contour[i]
        if t=='L' and i+2<len(contour):
            cx,cy=contour[i+1],contour[i+2]; pts.append((cx,cy)); i+=3
        elif t=='ARC' and i+3<len(contour):
            sw=contour[i+1]; nx,ny=contour[i+2],contour[i+3]
            pts.extend(arc_points(cx,cy,sw,nx,ny))
            cx,cy=nx,ny; pts.append((cx,cy)); i+=4
        else:
            i+=1
    if len(pts)<3: return None
    try:
        p=Polygon(pts)
        return p if p.area>1 else None
    except: return None

def layer_geom(layer):
    po=POURED[layer]
    outers=[]; holes=[]
    for f in po['fills']:
        src=f['source']
        if not isinstance(src,list) or not src: continue
        # src can be [contour] or [contour1, contour2...] ; first=outer rest=holes
        first=src[0]
        p=contour_poly(first)
        if p: outers.append(p)
        for h in src[1:]:
            hp=contour_poly(h)
            if hp: holes.append(hp)
    outer=unary_union(outers)
    if holes:
        outer=outer.difference(unary_union(holes))
    return outer

# TEST: known existing via points per layer must be COVERED
tests={
 16:[(3310.96,-3070),(3310.96,-2530),(3310,-2045)],
 18:[(3310.96,-3070),(3310.96,-2530)],
 15:[(3565,-3164.85)],
 17:[(3565,-3164.85)],
 1:[(50,-3065),(150,-3065)],
 2:[(3311,-2920.8),(3559.4,-2881.5)],
}
for lyr,pts in tests.items():
    g=layer_geom(lyr)
    print(f'layer {lyr}: area={g.area:.0f} valid={g.is_valid}')
    for p in pts:
        print(f'   {p}: covers={g.covers(Point(p))} d={g.distance(Point(p)):.2f}')
