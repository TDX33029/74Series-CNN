"""Parse Gerber in section-aware way to identify thermal relief spokes at power pads.

Usage: python -I thermal_geometry.py <gerber_dir>
"""
import sys, os, re, collections, math

BASE = sys.argv[1]
LAYERS = ['Gerber_InnerLayer1.G1','Gerber_InnerLayer2.G2',
          'Gerber_InnerLayer3.G3','Gerber_InnerLayer4.G4',
          'Gerber_TopLayer.GTL','Gerber_BottomLayer.GBL']
TARGETS = [
    (84.098,-43.688,'VLED via R2015'),
    (84.098,-77.978,'VLED via R2035'),
    (90.551,-80.387,'via RP1_2 +5V'),
    (3.811,-80.391,'J20101_1 +VLED'),
    (3.811,-75.311,'J20101_5 +5V'),
    (1.269,-77.849,'J20101_4 GND'),
    (95.834,-80.387,'LEDP1_1 GND'),
    (71.746,-64.630,'U2011_14 +5V'),
    (55.248,-41.745,'U2007_16 +5V'),
    (84.098,-70.400,'VLED via R2037'),
    (92.329,-54.610,'via near Q2004'),
]

def parse(path):
    sections = collections.defaultdict(lambda: {'flashes':[], 'draws':[], 'regions':[]})
    ap = {}
    cur_sec = 'HEADER'
    cur_ap = None
    cur_poly = None
    px=py=None
    with open(path, encoding='utf-8', errors='replace') as f:
        for ln, line in enumerate(f,1):
            s=line.strip()
            m=re.match(r'G04\s+(\w+)\s+(Start|End)',s)
            if m:
                cur_sec = m.group(1) if m.group(2)=='Start' else 'AFTER_'+m.group(1)
                continue
            m=re.match(r'%ADD(\d+)([A-Z])([\d.X]+)\*%',s)
            if m:
                ap[int(m.group(1))]=(m.group(2),m.group(3)); continue
            m=re.match(r'D(\d{2,})\*',s)
            if m:
                cur_ap=int(m.group(1)); continue
            if s.startswith('G36'):
                cur_poly=[]; continue
            if s.startswith('G37'):
                if cur_poly and len(cur_poly)>=3:
                    xs=[p[0] for p in cur_poly]; ys=[p[1] for p in cur_poly]
                    sections[cur_sec]['regions'].append((min(xs),min(ys),max(xs),max(ys),len(cur_poly)))
                cur_poly=None; continue
            mc=re.search(r'X(-?\d+)Y(-?\d+)(D0[123])\*',s)
            if not mc: continue
            x,y=int(mc.group(1))/1e5,int(mc.group(2))/1e5
            d=int(mc.group(3)[1:])
            if cur_poly is not None:
                cur_poly.append((x,y))
            if d==3:
                sections[cur_sec]['flashes'].append((x,y,cur_ap,ln))
            elif d==2:
                px,py=x,y
            elif d==1 and px is not None:
                sections[cur_sec]['draws'].append((px,py,x,y,cur_ap,ln))
                px,py=x,y
    return ap,sections

def main():
    data={n:parse(os.path.join(BASE,n)) for n in LAYERS}
    for n in LAYERS:
        ap,secs=data[n]
        print(f'=== {n} ===')
        for sec in ['Copper','TearDrop','Pad','Via','Track']:
            s=secs.get(sec,{'flashes':[],'draws':[],'regions':[]})
            print(f'  {sec:10s} flashes={len(s["flashes"]):5d} draws={len(s["draws"]):6d} regions={len(s["regions"]):4d}')
    print()
    for tx,ty,label in TARGETS:
        print(f'===== {label} @({tx:.3f},{ty:.3f}) =====')
        for n in LAYERS:
            ap,secs=data[n]
            for sec in ['Copper','TearDraw','TearDrop','Pad','Via','Track']:
                s=secs.get(sec)
                if not s: continue
                nf=[f for f in s['flashes'] if abs(f[0]-tx)<=1.5 and abs(f[1]-ty)<=1.5]
                nd=[d for d in s['draws'] if min(d[0],d[2])-0.1<=tx<=max(d[0],d[2])+0.1 and min(d[1],d[3])-0.1<=ty<=max(d[1],d[3])+0.1]
                nr=[r for r in s['regions'] if r[0]<=tx<=r[2] and r[1]<=ty<=r[3]]
                if nf or nd or nr:
                    print(f'  {n:24s} {sec:10s}: flashes={len(nf)} draws={len(nd)} regions={len(nr)}')
                    for f in nf[:8]: print(f'      flash({f[0]:.3f},{f[1]:.3f}) ap={f[2]}={ap.get(f[2])} L{f[3]}')
                    for d in nd[:8]:
                        w=math.hypot(d[2]-d[0],d[3]-d[1])
                        print(f'      draw ({d[0]:.3f},{d[1]:.3f})-({d[2]:.3f},{d[3]:.3f}) len={w:.3f} ap={d[4]}={ap.get(d[4])} L{d[5]}')
                    for r in nr[:3]: print(f'      region({r[0]:.2f},{r[1]:.2f})-({r[2]:.2f},{r[3]:.2f}) pts={r[4]}')
        print()

if __name__=='__main__':
    main()
