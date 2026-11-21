#!/usr/bin/env python3
import json,re,collections
B='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
b=json.load(open(B,encoding='utf-8'))
by={c['des']:c for c in b['comps']}
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
for d in ['U8001','U8002','U8026','U8048','U8156','U8125','U8031']:
    c=by[d];L,W=fpLW(c['fp'])
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'],p['x']+r-c['x']]
        ys += [p['y']-r-c['y'],p['y']+r-c['y']]
    print(f"{d} rot={c['rot']:3.0f} L={L:.1f} W={W:.1f} "
          f"pad_x_offset=({min(xs):.1f},{max(xs):.1f}) hw={max(abs(min(xs)),abs(max(xs))):.1f} "
          f"pad_y_offset=({min(ys):.1f},{max(ys):.1f}) vh={max(abs(min(ys)),abs(max(ys))):.1f}")
    # show pin col x offsets
    ox=sorted(set(round(p['x']-c['x'],1) for p in c['pins']))
    oy=sorted(set(round(p['y']-c['y'],1) for p in c['pins']))
    print('   pin x offsets',ox,'y offsets',oy)
    print('   pad sample',c['pins'][0]['pad'])
