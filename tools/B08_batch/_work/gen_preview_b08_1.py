#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 sim_dump.json 生成 B08-1_FC1 完整布局预览 SVG（纯离线绘图）。"""
import json, sys, re

d = json.load(open(sys.argv[1], encoding='utf-8'))
out = sys.argv[2]
poly = [o['polygon'] for o in d.get('outline', []) if o.get('polygon')][0]
X0, Yt, W, H = [float(x) for x in poly[1:5]]
X1, Y1 = X0 + W, Yt
Y0 = Yt - H

sc = 0.22
ox, oy = 24, 24
PW, PH = W * sc + ox * 2, H * sc + oy * 2 + 84
def tx(x): return ox + (x - X0) * sc
def ty(y): return oy + (Y1 - y) * sc

def body(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    if m:
        return float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4
    return None, None

sv = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{PW:.0f}" height="{PH:.0f}" viewBox="0 0 {PW:.0f} {PH:.0f}">',
    '<rect width="100%" height="100%" fill="#0d1117"/>',
    f'<text x="{ox}" y="16" fill="#e6edf3" font-size="14" font-weight="bold">B08-1_FC1 完整阶段A+B布局预览 (U分9列 + LED分组 + 阻容背面) — 单位 mil</text>',
]
sv.append(f'<rect x="{tx(X0):.1f}" y="{ty(Y1):.1f}" width="{W*sc:.1f}" height="{H*sc:.1f}" fill="#161b22" stroke="#8b949e" stroke-width="1.5"/>')

def box(x, y, w, h, stroke, fill, label=None, fs=8):
    bx, by = tx(x-w/2), ty(y+h/2)
    sv.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="0.8"/>')
    if label:
        sv.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#c9d1d9" font-size="{fs}" text-anchor="middle" dominant-baseline="middle">{label}</text>')

comps = d['comps']
for c in comps:
    if c['des'].startswith('J') and not c['des'].startswith('LED'):
        b = c['bbox']
        sv.append(f'<rect x="{tx(b["minX"]):.1f}" y="{ty(b["maxY"]):.1f}" width="{(b["maxX"]-b["minX"])*sc:.1f}" height="{(b["maxY"]-b["minY"])*sc:.1f}" fill="#484f5855" stroke="#f0883e" stroke-width="1.2"/>')
        sv.append(f'<text x="{tx(c["x"]):.1f}" y="{ty(c["y"]):.1f}" fill="#ffa657" font-size="11" text-anchor="middle" dominant-baseline="middle" transform="rotate(-90 {tx(c["x"]):.1f} {ty(c["y"]):.1f})">J {c["des"]}</text>')

for c in comps:
    if c['des'].startswith('U'):
        L, Bw = body(c['fp'])
        rot = abs(c.get('rot',0))%180
        w,h = (Bw,L) if rot==90 else (L,Bw)
        box(float(c['x']), float(c['y']), w, h, '#58a6ff', '#1f3a5f88', c['des'], 8)

for c in comps:
    if c['des'].startswith('Q'):
        L,Bw = body(c['fp'])
        rot = abs(c.get('rot',0))%180
        w,h = (Bw,L) if rot==90 else (L,Bw)
        box(float(c['x']), float(c['y']), w, h, '#bc8cff', '#3d2a5f88', None)

for c in comps:
    if c['des'].startswith('R'):
        box(float(c['x']), float(c['y']), 46, 24, '#3fb950', '#1f4f2f88', None)

leds = sorted([c for c in comps if c['des'].startswith('LED')], key=lambda c: -float(c['y']))
for c in leds:
    L,Bw = body(c['fp'])
    box(float(c['x']), float(c['y']), L, Bw, '#f778ba', '#5f2a4f88', None)
    if c['des']=='LEDP1' or 'BYTE0' in c['des'] or c['des']=='LED_RQ_SAT0':
        sv.append(f'<text x="{tx(float(c["x"]))-8:.1f}" y="{ty(float(c["y"])):.1f}" fill="#ff9bce" font-size="8" text-anchor="end" dominant-baseline="middle">{c["des"]}</text>')

if leds:
    def ytxt(i,s,col):
        yy=float(leds[i]['y'])
        sv.append(f'<text x="{tx(float(leds[i]["x"]))+98*sc/2+8:.1f}" y="{ty(yy):.1f}" fill="{col}" font-size="9" dominant-baseline="middle">{s}</text>')
    ytxt(0,'数据指示组(顶部,16)','#ff9bce')
    ytxt(16,'控制线组(中部,4)','#ff9bce')
    ytxt(20,'电源指示 LEDP1','#ff9bce')

ly = PH-58
sv.append(f'<text x="{ox}" y="{ly}" fill="#8b949e" font-size="10">图例：</text>')
items=[('#58a6ff','U×33 正面 layer1 rot90 (9列)'),('#f778ba','LED×21 正面 layer1 rot0 (x=3846)'),
       ('#bc8cff','Q×20 背面 layer2 (x=3535)'),('#3fb950','R×40+RP1 背面 layer2 (x=3455/3615)'),
       ('#f0883e','J 排针×1 固定不动')]
for i,(col,txt) in enumerate(items):
    xx=ox+60+(i%3)*260; yy=ly+(i//3)*16
    sv.append(f'<rect x="{xx:.1f}" y="{yy-8:.1f}" width="10" height="10" fill="{col}"/>')
    sv.append(f'<text x="{xx+15:.1f}" y="{yy:.1f}" fill="#c9d1d9" font-size="10" dominant-baseline="middle">{txt}</text>')
sv.append(f'<text x="{ox}" y="{PH-10}" fill="#8b949e" font-size="9">板框 x[0,3937] y[-3228,0] 与排针固定未动；U逐片实测本体/焊盘几何；LED节距122/跨组192；Q/R/RP按网表配对</text>')
sv.append('</svg>')
open(out,'w',encoding='utf-8').write('\n'.join(sv))
print(f'wrote {out} ({len(sv)} svg elements), comps={len(comps)}')
