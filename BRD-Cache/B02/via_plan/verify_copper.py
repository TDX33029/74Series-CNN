import json, math
from shapely.geometry import Point, Polygon, LineString
from shapely.ops import unary_union
import numpy as np

d = json.load(open('board_before.json', encoding='utf-8'))
POURED = {po['layer']: po for po in d['copper']['poured']}

def flatten_arc(x0,y0, sweep, x1,y1):
    """Given start, signed sweep(deg), end, produce interpolated points.
    We reconstruct the circle center from chord + sweep using I/J-less token format.
    The token stream is: [x0,y0,'ARC', sweep, x1,y1, ...]
    center derived: midpoint +/- perpendicular based on sweep sign.
    """
    mx,my=(x0+x1)/2,(y0+y1)/2
    dx,dy=x1-x0,y1-y0
    chord=math.hypot(dx,dy)
    a=math.radians(abs(sweep))/2
    if chord==0 or abs(math.sin(a))<1e-9:
        return []
    r=chord/2/math.sin(a)
    h=math.sqrt(max(0,r*r-(chord/2)**2))
    # two candidate centers
    nx,ny=-dy/chord,dx/chord
    c1=(mx+nx*h,my+ny*h); c2=(mx-nx*h,my-ny*h)
    # choose center so that sweep from p0 to p1 matches sign (CCW positive)
    def ccw_angle(c, p, q):
        a0=math.atan2(p[1]-c[1],p[0]-c[0]); a1=math.atan2(q[1]-c[1],q[0]-c[0])
        da=a1-a0
        while da<=-math.pi: da+=2*math.pi
        while da>math.pi: da-=2*math.pi
        if sweep>0 and da<0: da+=2*math.pi
        if sweep<0 and da>0: da-=2*math.pi
        return da
    c=c1 if abs(ccw_angle(c1,(x0,y0),(x1,y1)) - math.radians(sweep)) < abs(ccw_angle(c2,(x0,y0),(x1,y1)) - math.radians(sweep)) else c2
    a0=math.atan2(y0-c[1],x0-c[0]); span=math.radians(sweep)
    n=max(2,int(abs(span)*r/5)+1)
    pts=[]
    for k in range(1,n):
        a=a0+span*k/n
        pts.append((c[0]+r*math.cos(a), c[1]+r*math.sin(a)))
    return pts

def source_to_poly(src):
    """src is list of contours; each contour token list [x,y,'L',x,y,'ARC',sweep,x,y,...]"""
    polys=[]
    for contour in src:
        pts=[]
        i=0
        if not isinstance(contour,list) or len(contour)<2: continue
        # first two are x,y
        cx,cy=contour[0],contour[1]
        pts.append((cx,cy)); i=2
        while i < len(contour):
            tok=contour[i]
            if tok=='L':
                cx,cy=contour[i+1],contour[i+2]; pts.append((cx,cy)); i+=3
            elif tok=='ARC':
                sweep=contour[i+1]; nx,ny=contour[i+2],contour[i+3]
                pts.extend(flatten_arc(cx,cy,sweep,nx,ny))
                cx,cy=nx,ny; pts.append((cx,cy)); i+=4
            else:
                # maybe nested contour list
                if isinstance(tok,list):
                    # skip nested (holes) - treat separately later
                    i+=1
                else:
                    i+=1
        if len(pts)>=3:
            try:
                p=Polygon(pts)
                if p.is_valid and p.area>1: polys.append(p)
            except Exception: pass
    return polys

def layer_geom(layer):
    po=POURED[layer]
    parts=[]
    for f in po['fills']:
        parts.extend(source_to_poly(f['source']))
    return unary_union(parts) if parts else None

LAYER_NET={1:'GND',2:'GND',15:'+5V',16:'+VLED',17:'+5V',18:'+VLED'}
geoms={}
for lyr in [1,2,15,16,17,18]:
    g=layer_geom(lyr)
    geoms[lyr]=g
    print(f'layer {lyr} ({LAYER_NET[lyr]}): geom={None if g is None else (g.geom_type, round(g.area,0))}')

# candidate positions selected from search (with margin) - check copper coverage on target layers
cands = [
    ('+VLED','R2001_dup', 3321.0, -2940.8, [16,18]),
    ('+VLED','neck_above', 3311.0, -1577.6, [16,18]),
    ('+VLED','neck_below', 3311.0, -1477.6, [16,18]),
    ('+5V','U2002_stitch', 1520.0, -950.0, [15,17]),
    ('+5V','mid_stitch', 2000.0, -1990.0, [15,17]),
    ('GND','RP1_1_near', 3495.0, -3164.9, [1,2]),
    ('GND','Qcol_top', 3559.4, -431.5, [1,2]),
    ('GND','Qcol_bot', 3559.4, -2993.5, [1,2]),
]
print('\n=== candidate copper coverage ===')
for net,name,x,y,lyrs in cands:
    pt=Point(x,y)
    res=[]
    for lyr in lyrs:
        g=geoms[lyr]
        if g is None: res.append(f'L{lyr}:?')
        else:
            inside=g.covers(pt) or g.distance(pt)<12  # via pad radius 12mil can touch even if center in hole
            res.append(f'L{lyr}:{"COVER" if inside else "NO"} d={g.distance(pt):.1f}')
    print(f'  {net:<7} {name:<14} ({x:8.1f},{y:9.1f})  {"  ".join(res)}')
