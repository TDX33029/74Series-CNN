#!/usr/bin/env python3
"""Bounded 2-mil flood fill from a pad, exact clearance (offline)."""
import json, math, sys
from collections import deque
sys.path.insert(0, 'tools/routing_batch/_b092')
import router3 as R

def mm(v):
    v=float(v); return v*1000.0/25.4 if abs(v)<10 else v

def main():
    board, net, des, pin = sys.argv[1:5]
    radius = float(sys.argv[5]) if len(sys.argv)>5 else 400.0
    dump=json.load(open(board,encoding='utf-8'))
    PADC=5.98+5.0; TRKC=4.02+10.0; VIAC=5.98+12.01
    LAY=2   # phys layer 2 (plan layer index 1)
    padsL=[]
    for c in dump['components']:
        for p in c.get('pads',[]):
            sh=p.get('shape') or []
            if len(sh)<3: continue
            pl=p.get('layer')
            if not (pl==LAY or pl==12 or p.get('hole')): continue
            padsL.append(dict(x=p['x'],y=p['y'],kind=sh[0],w=mm(sh[1]),h=mm(sh[2]),
                              rot=float(p.get('rotation') or 0),net=(p.get('net') or '').strip(),
                              des=c.get('designator'),pin=p.get('padNumber')))
    lines=[l for l in dump['copper']['lines'] if l['layer']==LAY]
    vias=dump['copper']['vias']
    def sp(px,py,l):
        dx,dy=l['endX']-l['startX'],l['endY']-l['startY']; l2=dx*dx+dy*dy
        if l2<=1e-9: return math.hypot(px-l['startX'],py-l['startY'])
        t=max(0,min(1,((px-l['startX'])*dx+(py-l['startY'])*dy)/l2))
        return math.hypot(px-(l['startX']+t*dx),py-(l['startY']+t*dy))
    def free(x,y):
        for p in padsL:
            if p['net']==net: continue
            q=R.Pad(p['des'],p['pin'],p['net'],p['x'],p['y'],p['kind'],p['w'],p['h'],p['rot'],[0])
            if R.dist_pad(x,y,q)<PADC: return False
        for l in lines:
            if sp(x,y,l)<TRKC: return False
        for v in vias:
            if math.hypot(v['x']-x,v['y']-y)<VIAC: return False
        return True
    start=None
    for p in dump['components']:
        if p.get('designator')==des:
            for q in p['pads']:
                if q.get('padNumber')==pin: start=(q['x'],q['y'])
    print('start',start,'radius',radius)
    STEP=2.0
    sx,sy=start
    seen=set(); dq=deque()
    # seed: all lattice points within the pad
    # seed ONLY inside the pad we start from (never jump a wall)
    for i in range(-12,13):
        for j in range(-12,13):
            x=round(sx/STEP)*STEP+i*STEP; y=round(sy/STEP)*STEP+j*STEP
            q=None
            for comp in dump['components']:
                if comp.get('designator')==des:
                    for pad in comp['pads']:
                        if pad.get('padNumber')==pin:
                            sh=pad.get('shape') or []
                            q=R.Pad(des,pin,net,pad['x'],pad['y'],sh[0],mm(sh[1]),mm(sh[2]),
                                    float(pad.get('rotation') or 0),[0])
            if q is not None and R.dist_pad(x,y,q)<=0.0:
                seen.add((round(x,1),round(y,1))); dq.append((x,y))
    maxr=0; n=0
    while dq:
        x,y=dq.popleft(); n+=1
        r_=math.hypot(x-sx,y-sy)
        maxr=max(maxr,r_)
        if r_>radius: continue
        for ox,oy in ((STEP,0),(-STEP,0),(0,STEP),(0,-STEP),(STEP,STEP),(STEP,-STEP),(-STEP,STEP),(-STEP,-STEP)):
            nx,ny=x+ox,y+oy
            k=(round(nx,1),round(ny,1))
            if k in seen: continue
            if not free(nx,ny): continue
            seen.add(k); dq.append((nx,ny))
    xs=[p[0] for p in seen]; ys=[p[1] for p in seen]
    print('cells=%d max_radius=%.1f bbox x %.0f..%.0f y %.0f..%.0f'%(len(seen),maxr,min(xs),max(xs),min(ys),max(ys)))

if __name__=='__main__':
    main()
