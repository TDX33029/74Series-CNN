"""Determine whether via/pad connections to inner planes are thermal-relief or solid.

For each target point, collect vertices of the big Copper region polygon within
a radius; a clearance ring produces many vertices at ~0.3-0.8 mm, while a solid
connection leaves no vertices nearby. Thermal spokes leave 4 gaps in the ring.

Usage: python -I plane_cutout_audit.py <gerber_dir>
"""
import sys, os, re, math, collections

BASE = sys.argv[1]
LAYERS = ['Gerber_InnerLayer1.G1','Gerber_InnerLayer2.G2',
          'Gerber_InnerLayer3.G3','Gerber_InnerLayer4.G4']
TARGETS = [
    (84.098,-43.688,'VLED via near R2015'),
    (84.098,-77.978,'VLED via near R2035'),
    (90.551,-80.387,'via RP1_2 +5V / GND plane'),
    (3.811,-75.311,'J20101_5 +5V PTH'),
    (1.269,-77.849,'J20101_4 GND PTH'),
    (95.834,-80.387,'LEDP1_1 GND PTH'),
    (92.329,-54.610,'via near Q2004 (GND?)'),
]

def parse_polygons(path):
    polys=[]
    cur=None
    sec='HEADER'
    with open(path,encoding='utf-8',errors='replace') as f:
        for ln,line in enumerate(f,1):
            s=line.strip()
            if s.startswith('G04 Copper Start'): sec='COPPER'
            elif s.startswith('G04 Copper End'): sec='AFTER_COPPER'
            if s.startswith('G36'):
                cur=[]; continue
            if s.startswith('G37'):
                if cur and len(cur)>=3: polys.append(cur)
                cur=None; continue
            if cur is not None:
                m=re.search(r'X(-?\d+)Y(-?\d+)',s)
                if m: cur.append((int(m.group(1))/1e5,int(m.group(2))/1e5,ln))
    return polys

def radial_stats(pts,tx,ty,r=1.5):
    rs=[]
    for x,y,ln in pts:
        d=math.hypot(x-tx,y-ty)
        if d<=r: rs.append((d,x,y,ln))
    rs.sort()
    return rs

def main():
    for name in LAYERS:
        polys=parse_polygons(os.path.join(BASE,name))
        print(f'=== {name}: {len(polys)} polygons ===')
        pts=[p for poly in polys for p in poly]
        print(f'  total vertices={len(pts)}')
        for tx,ty,label in TARGETS:
            near=radial_stats(pts,tx,ty,1.5)
            # group into radial bins
            bins=collections.Counter()
            for d,x,y,ln in near:
                bins[round(d,1)]+=1
            print(f'  -- {label} ({tx},{ty}): {len(near)} vertices within 1.5mm')
            print('     radial bins:', dict(sorted(bins.items())))
            if near:
                print('     closest 12:', [(round(d,3),round(x,3),round(y,3)) for d,x,y,ln in near[:12]])
        print()

if __name__=='__main__':
    main()
