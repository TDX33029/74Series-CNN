#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 sim_dump.json 生成 B09-1_FC2 完整布局预览 SVG（纯离线绘图，不碰 EDA）。
用法: python -I gen_preview_b091.py <sim_dump.json> <out.svg>
"""
import json, sys, re
d = json.load(open(sys.argv[1], encoding='utf-8')); out = sys.argv[2]
poly = [o['polygon'] for o in d.get('outline', []) if o.get('polygon')][0]
X0, Yt, W, H = [float(x) for x in poly[1:5]]
X1, Y1 = X0 + W, Yt; Y0 = Yt - H
sc = 0.22; ox, oy = 24, 24
PW, PH = W * sc + ox * 2, H * sc + oy * 2 + 84
def tx(x): return ox + (x - X0) * sc
def ty(y): return oy + (Y1 - y) * sc
def body(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)
sv = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{PW:.0f}" height="{PH:.0f}" viewBox="0 0 {PW:.0f} {PH:.0f}">',
      '<rect width="100%" height="100%" fill="#0d1117"/>',
      f'<text x="{ox}" y="16" fill="#e6edf3" font-size="14" font-weight="bold">B09-1_FC2 完整阶段A+B布局预览 (U 32片9列 + LED 21个分组 + 阻容背面) — 单位 mil</text>',
      f'<rect x="{tx(X0):.1f}" y="{ty(Y1):.1f}" width="{W*sc:.1f}" height="{H*sc:.1f}" fill="#161b22" stroke="#8b949e" stroke-width="1.5"/>']
def box(x, y, w, h, stroke, fill, label=None, fs=8):
    bx, by = tx(x - w / 2), ty(y + h / 2)
    sv.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="0.8"/>')
    if label:
        sv.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#c9d1d9" font-size="{fs}" text-anchor="middle" dominant-baseline="middle">{label}</text>')
comps = d['comps']
# J (fixed)
for c in comps:
    if c['des'].startswith('J') and not c['des'].startswith('LED'):
        b = c['bbox']
        sv.append(f'<rect x="{tx(b["minX"]):.1f}" y="{ty(b["maxY"]):.1f}" width="{(b["maxX"]-b["minX"])*sc:.1f}" height="{(b["maxY"]-b["minY"])*sc:.1f}" fill="#484f5855" stroke="#f0883e" stroke-width="1.2"/>')
        sv.append(f'<text x="{tx(c["x"]):.1f}" y="{ty(c["y"]):.1f}" fill="#ffa657" font-size="11" text-anchor="middle" dominant-baseline="middle" transform="rotate(-90 {tx(c["x"]):.1f} {ty(c["y"]):.1f})">J {c["des"]}</text>')
# U (front layer1, rot=90) —— 按列着色
COLX = [380.0, 778.0, 1176.0, 1574.0, 1972.0, 2370.0, 2768.0, 3166.0, 3564.0]
COLORS = ['#58a6ff', '#79c0ff', '#a5d6ff', '#388bfd', '#1f6feb',
          '#3fb950', '#56d364', '#d29922', '#e3b341']
for c in comps:
    if c['des'].startswith('U'):
        L, Bw = body(c['fp']); rot = abs(c.get('rot', 0)) % 180
        w, h = (Bw, L) if rot == 90 else (L, Bw)
        cx = float(c['x']); ci = min(range(9), key=lambda i: abs(cx - COLX[i]))
        box(cx, float(c['y']), w, h, COLORS[ci], '#1f3a5f88', c['des'], 6.5)
# Q (back layer2)
for c in comps:
    if c['des'].startswith('Q') and not c['des'].startswith('RP'):
        L, Bw = body(c['fp'])
        box(float(c['x']), float(c['y']), Bw, L, '#bc8cff', '#3d2a5f88', None)
# R / RP (back layer2)
for c in comps:
    if c['des'].startswith('R'):
        box(float(c['x']), float(c['y']), 46, 24, '#3fb950', '#1f4f2f88', None)
# LED (front layer1, right column)
leds = sorted([c for c in comps if c['des'].startswith('LED')], key=lambda c: -float(c['y']))
for c in leds:
    L, Bw = body(c['fp'])
    box(float(c['x']), float(c['y']), L, Bw, '#f778ba', '#5f2a4f88', None)
    if c['des'] in ('LEDP1', 'LED_DATA0', 'LED_FC2_REQ_Q0'):
        sv.append(f'<text x="{tx(float(c["x"]))-8:.1f}" y="{ty(float(c["y"])):.1f}" fill="#ff9bce" font-size="8" text-anchor="end" dominant-baseline="middle">{c["des"]}</text>')
if leds:
    bw = body(leds[0]['fp'])[0]
    def ytxt(i, s):
        sv.append(f'<text x="{tx(float(leds[i]["x"]))+bw*sc/2+8:.1f}" y="{ty(float(leds[i]["y"])):.1f}" fill="#ff9bce" font-size="9" dominant-baseline="middle">{s}</text>')
    ytxt(0, '数据指示组(顶,13)'); ytxt(13, '控制线组(中,7)'); ytxt(20, '电源 LEDP1')
# legend
ly = PH - 58
sv.append(f'<text x="{ox}" y="{ly}" fill="#8b949e" font-size="10">图例：</text>')
items = [('#58a6ff', 'U×32 正面 layer1 rot90 (9列)'), ('#f778ba', 'LED×21 正面 layer1 rot0 (x≈3846)'),
         ('#bc8cff', 'Q×20 背面 layer2 (x=3535)'), ('#3fb950', 'R×40+RP1 背面 layer2 (x=3467/3603)'),
         ('#f0883e', 'J 排针×1 固定不动')]
for i, (col, txt) in enumerate(items):
    xx = ox + 60 + (i % 3) * 260; yy = ly + (i // 3) * 16
    sv.append(f'<rect x="{xx:.1f}" y="{yy-8:.1f}" width="10" height="10" fill="{col}"/>')
    sv.append(f'<text x="{xx+15:.1f}" y="{yy:.1f}" fill="#c9d1d9" font-size="10" dominant-baseline="middle">{txt}</text>')
sv.append(f'<text x="{ox}" y="{PH-10}" fill="#8b949e" font-size="9">板框 x[0,3937] y[-3228,0] 与 J 固定未动；LED 节距122/跨组192；同层U-U最小焊盘净距 23.49mil；Q/R/RP 按网表net严格配对</text>')
sv.append('</svg>')
open(out, 'w', encoding='utf-8').write('\n'.join(sv))
print(f'wrote {out}, comps={len(comps)}')
