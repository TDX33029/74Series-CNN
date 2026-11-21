#!/usr/bin/env python3
"""Analyze the 9 true DRC clearance failures using actual pad shapes."""
import json, math, sys
p='tools/B08_batch/plans/B08-4_FC1/sim_dump.json'
d=json.load(open(p,encoding='utf-8'))
cs={c['des']:c for c in d['comps'] if c.get('des')}

PAIRS=[('J20704','64','U9143','1'),  # J pin num 1 corresponds to n='1' or '64'? report says J20704_1
       ('U9007','1','U9010','14'),
       ('U9007','1','U9010','15'),
       ('U9009','15','U9029','1'),
       ('U9009','14','U9029','1'),
       ('U9017','1','U9004','15'),
       ('U9017','1','U9004','14'),
       ('U9022','16','U9143','1'),
       ('U9022','15','U9143','1'),
      ]

def padinfo(des,n):
    c=cs[des]
    for pp in c['pins']:
        if pp['n']==str(n):
            pa=pp['pad']
            # pad rot after component rotation
            return dict(des=des,n=n,x=pp['x'],y=pp['y'],pad=pa,net=pp['net'],
                        prot=pp.get('rot'),cx=c['x'],cy=c['y'],fp=c['fp'],rot=c['rot'])
    return None

for a,an,b,bn in PAIRS:
    A=padinfo(a,an); B=padinfo(b,bn)
    if not A or not B:
        print('MISSING',a,an,b,bn); continue
    dx=abs(A['x']-B['x']); dy=abs(A['y']-B['y'])
    # true x half-width: pad dims swapped if component rot delta is 90
    def hw(pp):
        pa=pp['pad']; w,h=pa[1],pa[2]
        # prot = pad rotation after transform; original pad rot + delta
        prot=abs(pp['prot'] or 0)%180
        # odd multiples of 90 -> swap
        return (h/2) if (prot==90) else (w/2)
    def hh(pp):
        pa=pp['pad']; w,h=pa[1],pa[2]
        prot=abs(pp['prot'] or 0)%180
        return (w/2) if (prot==90) else (h/2)
    hA=hw(A); hB=hw(B); vA=hh(A); vB=hh(B)
    rA=max(A['pad'][1],A['pad'][2])/2; rB=max(B['pad'][1],B['pad'][2])/2
    off=math.hypot(A['x']-B['x'],A['y']-B['y'])-rA-rB
    xgap=dx-(hA+hB); ygap=dy-(vA+vB)
    print('%s_%s <-> %s_%s'%(a,an,b,bn))
    print('  A at (%.1f,%.1f) pad=%s prot=%s hw=%.2f hh=%.2f r=%.2f fp=%s'%(A['x'],A['y'],A['pad'],A['prot'],hA,vA,rA,A['fp']))
    print('  B at (%.1f,%.1f) pad=%s prot=%s hw=%.2f hh=%.2f r=%.2f fp=%s'%(B['x'],B['y'],B['pad'],B['prot'],hB,vB,rB,B['fp']))
    print('  dx=%.1f dy=%.1f | x-gap=%.2f y-gap=%.2f | offline-circle gap=%.2f'%(dx,dy,xgap,ygap,off))
    print()
