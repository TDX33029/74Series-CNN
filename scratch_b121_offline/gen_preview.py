#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline preview SVG for B12-1_HOSTIO full stage A+B layout."""
import json, sys, re

d = json.load(open(sys.argv[1], encoding='utf-8'))
out = sys.argv[2]
poly = [o['polygon'] for o in d.get('outline', []) if o.get('polygon')][0]
X0, Yt, W, H = [float(x) for x in poly[1:5]]
X1, Y1 = X0 + W, Yt
Y0 = Yt - H

sc = 0.22
ox, oy = 24, 24
PW, PH = W * sc + ox * 2 + 60, H * sc + oy * 2 + 96
def tx(x): return ox + (x - X0) * sc
def ty(y): return oy + (Y1 - y) * sc

def body(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    if m: return float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4
    return None, None

sv = [
 f'<svg xmlns="http://www.w3.org/2000/svg" width="{PW:.0f}" height="{PH:.0f}" viewBox="0 0 {PW:.0f} {PH:.0f}">',
 '<rect width="100%" height="100%" fill="#0d1117"/>',
 f'<text x="{ox}" y="16" fill="#e6edf3" font-size="14" font-weight="bold">B12-1_HOSTIO 完整阶段A+B布局预览 (U 3列 + LED 21 + Q21/R70/RP 背面) — mil</text>',
]
sv.append(f'<rect x="{tx(X0):.1f}" y="{ty(Y1):.1f}" width="{W*sc:.1f}" height="{H*sc:.1f}" fill="#161b22" stroke="#8b949e" stroke-width="1.5"/>')

def box(x, y, w, h, stroke, fill, label=None, fs=7):
    bx, by = tx(x - w/2), ty(y + h/2)
    sv.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="0.8"/>')
    if label:
        sv.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#c9d1d9" font-size="{fs}" text-anchor="middle" dominant-baseline="middle">{label}</text>')

comps = d['comps']
# fixed J
for c in comps:
    if c['des'].startswith('J') and not c['des'].startswith('LED'):
        b = c['bbox']
        sv.append(f'<rect x="{tx(b["minX"]):.1f}" y="{ty(b["maxY"]):.1f}" width="{(b["maxX"]-b["minX"])*sc:.1f}" height="{(b["maxY"]-b["minY"])*sc:.1f}" fill="#484f5855" stroke="#f0883e" stroke-width="1.2"/>')
        sv.append(f'<text x="{tx(c["x"]):.1f}" y="{ty(c["y"]):.1f}" fill="#ffa657" font-size="10" text-anchor="middle" dominant-baseline="middle" transform="rotate(-90 {tx(c["x"]):.1f} {ty(c["y"]):.1f})">J {c["des"]}</text>')
# U
for c in comps:
    if c['des'].startswith('U'):
        L, Bw = body(c['fp']); rot = abs(c.get('rot',0))%180
        w,h = (Bw,L) if rot==90 else (L,Bw)
        box(float(c['x']), float(c['y']), w, h, '#58a6ff', '#1f3a5f88', c['des'], 8)
# Q
for c in comps:
    if c['des'].startswith('Q'):
        L, Bw = body(c['fp'])
        box(float(c['x']), float(c['y']), L, Bw, '#bc8cff', '#3d2a5f88', None)
# R / RP
for c in comps:
    if c['des'].startswith('R'):
        box(float(c['x']), float(c['y']), 46, 24, '#3fb950', '#1f4f2f88', None)
# D/SW/X (other front components)
for c in comps:
    if c['des'].startswith(('D','SW','X')):
        box(float(c['x']), float(c['y']), 80, 60, '#d29922', '#4a3a1088', c['des'], 6)
# LED
leds = sorted([c for c in comps if c['des'].startswith('LED')], key=lambda c: -float(c['y']))
for c in leds:
    L, Bw = body(c['fp'])
    box(float(c['x']), float(c['y']), L, Bw, '#f778ba', '#5f2a4f88', None)
    sv.append(f'<text x="{tx(float(c["x"]))-L*sc/2-6:.1f}" y="{ty(float(c["y"])):.1f}" fill="#ff9bce" font-size="6.5" text-anchor="end" dominant-baseline="middle">{c["des"]}</text>')
# group annotations
if leds:
    def ytxt(i, s, col):
        yy = float(leds[i]['y']); xx = float(leds[i]['x'])
        sv.append(f'<text x="{tx(xx)+L*sc/2+8:.1f}" y="{ty(yy):.1f}" fill="{col}" font-size="9" dominant-baseline="middle">{s}</text>')
    ytxt(0,  '数据/状态组 (11)', '#ff9bce')
    ytxt(11, '控制线组 (9)', '#ff9bce')
    ytxt(20, '电源 LEDP1', '#ff9bce')
# legend
ly = PH - 74
sv.append(f'<text x="{ox}" y="{ly}" fill="#8b949e" font-size="10">图例：</text>')
items = [('#58a6ff','U×5 正面 layer1 rot90 (C1=400/C2=850/C3=1300)'),
         ('#f778ba','LED×21 正面 layer1 rot0 (x=3845,节距122/跨组192)'),
         ('#bc8cff','Q×21 背面 layer2 (20×3535 + 并联Q1@3250)'),
         ('#3fb950','R×70 + RP1 背面 layer2 (3467/3535/3603 + 上拉2850-3150)'),
         ('#d29922','D×4 / SW / X 正面 layer1 (中部空区)'),
         ('#f0883e','J 排针×1 固定不动')]
for i,(col,txt) in enumerate(items):
    xx = ox + 60 + (i%2)*360; yy = ly + (i//2)*16 + 12
    sv.append(f'<rect x="{xx:.1f}" y="{yy-8:.1f}" width="10" height="10" fill="{col}"/>')
    sv.append(f'<text x="{xx+15:.1f}" y="{yy:.1f}" fill="#c9d1d9" font-size="9" dominant-baseline="middle">{txt}</text>')
sv.append(f'<text x="{ox}" y="{PH-8}" fill="#8b949e" font-size="9">板框 x[0,3937] y[-3228,0] 固定未动；同层U-U最小焊盘gap=67.19mil；verify_led FAIL 因本板21Q/70R非标准数量(工具限制)</text>')
sv.append('</svg>')
open(out,'w',encoding='utf-8').write('\n'.join(sv))
print(f'wrote {out}, comps={len(comps)}')
