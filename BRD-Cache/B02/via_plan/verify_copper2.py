import json, math
from shapely.geometry import Point, Polygon
from shapely.validation import make_valid

d = json.load(open('board_before.json', encoding='utf-8'))
POURED = {po['layer']: po for po in d['copper']['poured']}

def arc_points(x0,y0,sweep,x1,y1,maxchord=8):
    mx,my=(x0+x1)/2,(y0+y1)/2
    dx,dy=x1-x0,y1-y0; chord=math.hypot(dx,dy)
    a=math.radians(abs(sweep))/2
    if chord<1e-6 or abs(math.sin(a))<1e-9: return []
    r=chord/(2*math.sin(a)); h=math.sqrt(max(0,r*r-(chord/2)**2))
    ux,uy=-dy/chord,dx/chord
    cands=[(mx+ux*h,my+uy*h),(mx-ux*h,my-uy*h)]
    def sweep_ccw(c):
        a0=math.atan2(y0-c[1],x0-c[0]); a1=math.atan2(y1-c[1],x1-c[0])
        da=a1-a0
        while da<=-math.pi: da+=2*math.pi
        while da>math.pi: da-=2*math.pi
        target=math.radians(sweep); best=da
        for k in (-2,-1,0,1,2):
            cand=da+2*math.pi*k
            if abs(cand-target)<abs(best-target): best=cand
        return best
    c=min(cands,key=lambda c:abs(sweep_ccw(c)-math.radians(sweep)))
    span=sweep_ccw(c); a0=math.atan2(y0-c[1],x0-c[0])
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
            pts.extend(arc_points(cx,cy,sw,nx,ny)); cx,cy=nx,ny; pts.append((cx,cy)); i+=4
        else: i+=1
    if len(pts)<3: return None
    try:
        p=Polygon(pts)
        if not p.is_valid: p=make_valid(p)
        return p if p.area>0.5 else None
    except: return None

def point_in_layer(layer,x,y,r=12):
    """Return (covered, min_dist) considering via pad radius r can touch copper."""
    po=POURED[layer]
    pt=Point(x,y)
    mind=1e9; covered=False
    for f in po['fills']:
        src=f['source']
        if not isinstance(src,list) or not src: continue
        p=contour_poly(src[0])
        if p is None: continue
        dd=p.distance(pt)
        if dd<mind: mind=dd
        if p.covers(pt) or dd<=r:
            # need to make sure not inside a hole of this fill
            inhole=False
            for h in src[1:]:
                hp=contour_poly(h)
                if hp is not None and hp.covers(pt): inhole=True; break
            if not inhole: covered=True
        if covered: break
    return covered,mind

# validate with known existing vias
tests={16:[(3310.96,-3070),(3310.96,-2530)],18:[(3310.96,-3070)],
       15:[(3565,-3164.85)],17:[(3565,-3164.85)],
       1:[(50,-3065)],2:[(3311,-2920.8)]}
print('=== validation on existing vias ===')
for lyr,pts in tests.items():
    for p in pts:
        cov,dd=point_in_layer(lyr,*p)
        print(f'  L{lyr} {p}: covered={cov} d={dd:.1f}')

cands=[('+VLED','R2001_dup',3321.0,-2940.8,[16,18]),
 ('+VLED','neck_above',3311.0,-1577.6,[16,18]),('+VLED','neck_below',3311.0,-1477.6,[16,18]),
 ('+5V','U2002_stitch',1520.0,-950.0,[15,17]),('+5V','mid_stitch',2000.0,-1990.0,[15,17]),
 ('GND','RP1_1_near',3495.0,-3164.9,[1,2]),('GND','Qcol_top',3559.4,-431.5,[1,2]),
 ('GND','Qcol_bot',3559.4,-2993.5,[1,2])]
print('\n=== candidates ===')
for net,name,x,y,lyrs in cands:
    res=[]
    for l in lyrs:
        cov,dd=point_in_layer(l,x,y)
        res.append(f'L{l}:{"COVER" if cov else "NO"} d={dd:.1f}')
    print(f'  {net:<7} {name:<14} ({x:8.1f},{y:9.1f})  {"  ".join(res)}')
