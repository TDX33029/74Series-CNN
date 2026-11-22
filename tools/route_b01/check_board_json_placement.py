#!/usr/bin/env python3
"""核查历史board.json的布局是否合规(元件在板框内)。只读。"""
import sys, json, os
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BOARDS = [
    ('B02_TIMING', 'tools/B02_batch/data/B02_TIMING_board.json'),
    ('B03-1_MEMORY', 'tools/B03_batch/data/B03-1_MEMORY_board.json'),
    ('B03-2_MEMORY', 'tools/B03_batch/data/B03-2_MEMORY_board.json'),
    ('B03-3_MEMORY', 'tools/B03_batch/data/B03-3_MEMORY_board.json'),
    ('B03-4_MEMORY', 'tools/B03_batch/data/B03-4_MEMORY_board.json'),
    ('B03-5_MEMORY', 'tools/B03_batch/data/B03-5_MEMORY_board.json'),
    ('B03-6_MEMORY', 'tools/B03_batch/data/B03-6_MEMORY_board.json'),
    ('B03-7_MEMORY', 'tools/B03_batch/data/B03-7_MEMORY_board.json'),
    ('B03-8_MEMORY', 'tools/B03_batch/data/B03-8_MEMORY_board.json'),
    ('B04-1_CONV1', 'tools/b04_batch/data/B04-1_CONV1_board.json'),
    ('B04-2_CONV1', 'tools/b04_batch/data/B04-2_CONV1_board.json'),
    ('B04-3_CONV1', 'tools/b04_batch/data/B04-3_CONV1_board.json'),
    ('B04-4_CONV1', 'tools/b04_batch/data/B04-4_CONV1_board.json'),
    ('B04-5_CONV1', 'tools/b04_batch/data/B04-5_CONV1_board.json'),
    ('B04-6_CONV1', 'tools/b04_batch/data/B04-6_CONV1_board.json'),
]

def outline_bbox(ol):
    pts=[]
    for o in ol:
        poly=o.get('polygon',o) if isinstance(o,dict) else o
        # polygon 形如 [x1,y1,x2,y2,...] 或点列表
        if isinstance(poly,list):
            for v in poly:
                if isinstance(v,(int,float)):
                    pts.append(v)
    if len(pts)>=4:
        xs=pts[0::2]; ys=pts[1::2]
        return min(xs),min(ys),max(xs),max(ys)
    return None

print('%-16s %-6s %-28s %-24s %s'%('板','元件','board.json y范围','板框bbox y范围','判定'))
for name,p in BOARDS:
    if not os.path.exists(p):
        print('%-16s MISSING %s'%(name,p)); continue
    d=json.load(open(p,encoding='utf-8'))
    comps=d.get('comps',[])
    ys=[float(c['y']) for c in comps]
    bb=outline_bbox(d.get('outline',[]))
    if bb:
        inb=sum(1 for c in comps if bb[1]<=float(c['y'])<=bb[3] and bb[0]<=float(c['x'])<=bb[2])
    else:
        inb=-1
    verdict='OK' if inb==len(comps) and inb>0 else ('BAD' if inb>=0 else 'NO_BBOX')
    bby='[%.0f,%.0f]'%(bb[1],bb[3]) if bb else '?'
    print('%-16s %-6d %-28s %-24s %s(in=%d/%d)'%(
        name,len(comps),'[%.0f,%.0f]'%(min(ys),max(ys)),bby,verdict,inb,len(comps)))
