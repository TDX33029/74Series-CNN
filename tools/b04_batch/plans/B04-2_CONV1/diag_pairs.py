#!/usr/bin/env python3
"""诊断指定dump中违规器件对的最近焊盘对：列出pad偏移/半径/网络。"""
import json, math, sys

dump = json.load(open(sys.argv[1], encoding='utf-8'))
focus = set(sys.argv[2:]) if len(sys.argv) > 2 else None
comps = [c for c in dump['comps'] if c.get('des')]
pads = {}
for c in comps:
    ps = []
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        ps.append((float(p['x']), float(p['y']), r, p.get('net') or '', p.get('pad')))
    pads[c['des']] = (c, ps)

names = sorted(pads)
for i, a in enumerate(names):
    ca, pa = pads[a]
    for b in names[i+1:]:
        cb, pb = pads[b]
        if focus and not ({a,b} <= focus): continue
        if ca.get('layer') != cb.get('layer'): continue
        best = None
        for x1,y1,r1,n1,pad1 in pa:
            for x2,y2,r2,n2,pad2 in pb:
                if n1 and n2 and n1==n2: continue
                g = math.hypot(x1-x2,y1-y2)-r1-r2
                if best is None or g < best[0]:
                    best = (g, x1-ca['x'],y1-ca['y'],r1,n1,pad1,
                            x2-cb['x'],y2-cb['y'],r2,n2,pad2)
        if best and best[0] < 9:
            g,ax,ay,ar,an,ap,bx,by,br,bn,bpad = best
            print(f"{a}(x={ca['x']:.1f},y={ca['y']:.1f}) <-> {b}(x={cb['x']:.1f},y={cb['y']:.1f}) gap={g:.2f}")
            print(f"   A pad off=({ax:.1f},{ay:.1f}) r={ar:.1f} net={an} raw={ap}")
            print(f"   B pad off=({bx:.1f},{by:.1f}) r={br:.1f} net={bn} raw={bpad}")
            print(f"   dx={(ca['x']+ax)-(cb['x']+bx):.2f} dy={(ca['y']+ay)-(cb['y']+by):.2f}")
