#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 sim_dump.json 生成 B13_LUT_REF 完整阶段A+B布局预览 SVG（纯离线）。
用法: python -I gen_preview.py <sim_dump.json> <out.svg>
"""
import json, sys, re

d = json.load(open(sys.argv[1], encoding='utf-8'))
out = sys.argv[2]
poly = [o['polygon'] for o in d.get('outline', []) if o.get('polygon')][0]
X0, Yt, W, H = [float(x) for x in poly[1:5]]
X1, Y1 = X0 + W, Yt
Y0 = Yt - H
sc = 0.22; ox, oy = 24, 24
PW, PH = W * sc + ox * 2, H * sc + oy * 2 + 96
def tx(x): return ox + (x - X0) * sc
def ty(y): return oy + (Y1 - y) * sc
def body(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)
sv = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="%.0f" height="%.0f" viewBox="0 0 %.0f %.0f">' % (PW, PH, PW, PH),
    '<rect width="100%" height="100%" fill="#0d1117"/>',
    '<text x="%d" y="16" fill="#e6edf3" font-size="14" font-weight="bold">B13_LUT_REF 完整阶段A+B布局预览 (6U分3列 + 25LED单列 + 24Q/48R/1RP背面; 无J) — 单位 mil</text>' % ox,
    '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#161b22" stroke="#8b949e" stroke-width="1.5"/>' % (
        tx(X0), ty(Y1), W * sc, H * sc),
]
def box(x, y, w, h, stroke, fill, label=None, fs=8):
    bx, by = tx(x - w / 2), ty(y + h / 2)
    sv.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="%s" stroke-width="0.8"/>' % (
        bx, by, w * sc, h * sc, fill, stroke))
    if label:
        sv.append('<text x="%.1f" y="%.1f" fill="#c9d1d9" font-size="%d" text-anchor="middle" dominant-baseline="middle">%s</text>' % (
            tx(x), ty(y), fs, label))
comps = d['comps']
# U (front layer1, rot=90, 3 columns)
for c in comps:
    if c['des'].startswith('U'):
        L, Bw = body(c['fp']); rot = abs(c.get('rot', 0)) % 180
        w, h = (Bw, L) if rot == 90 else (L, Bw)
        box(float(c['x']), float(c['y']), w, h, '#58a6ff', '#1f3a5f88', c['des'], 8)
# Q (back layer2)
for c in comps:
    if c['des'].startswith('Q'):
        L, Bw = body(c['fp'])
        box(float(c['x']), float(c['y']), Bw, L, '#bc8cff', '#3d2a5f88', c['des'], 6)
# R / RP (back layer2)
for c in comps:
    if c['des'].startswith('R'):
        box(float(c['x']), float(c['y']), 46, 24, '#3fb950', '#1f4f2f88', None)
# LED (front layer1, right column)
leds = sorted([c for c in comps if c['des'].startswith('LED')], key=lambda c: -float(c['y']))
for c in leds:
    L, Bw = body(c['fp'])
    box(float(c['x']), float(c['y']), L, Bw, '#f778ba', '#5f2a4f88', None)
    bw = L
    sv.append('<text x="%.1f" y="%.1f" fill="#ff9bce" font-size="7.2" dominant-baseline="middle">%s</text>' % (
        tx(float(c['x'])) + bw * sc / 2 + 6, ty(float(c['y'])), c['des']))
# group dividers
if leds:
    def grp(i, s, col):
        yy = ty(float(leds[i]['y']))
        sv.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="0.8" stroke-dasharray="3,3"/>' % (
            tx(float(leds[i]['x'])) - 40, yy, tx(float(leds[i]['x'])) + 40, yy, col))
        sv.append('<text x="%.1f" y="%.1f" fill="%s" font-size="8.5" text-anchor="end" dominant-baseline="middle">%s</text>' % (
            tx(float(leds[i]['x'])) - 44, yy, col, s))
    grp(0, '数据组 A0-A5 (6)', '#79c0ff')
    grp(6, '数据组 LUT_A0-A15 (16)', '#79c0ff')
    grp(22, '控制组 LATCH (2)', '#d2a8ff')
    grp(24, '电源 LEDP1 (1)', '#ffa657')
# legend
ly = PH - 72
sv.append('<text x="%d" y="%d" fill="#8b949e" font-size="10">图例：</text>' % (ox, ly))
items = [
    ('#58a6ff', 'U×6 正面 layer1 rot90 (3列: x=400/1000/1600)'),
    ('#f778ba', 'LED×25 正面 layer1 rot0 (x=3845, 节距120)'),
    ('#bc8cff', 'Q×24 背面 layer2 (x=3535)'),
    ('#3fb950', 'R×48 + RP1 背面 layer2 (x=3467/3603)'),
    ('#ffa657', '无排针J; 板框固定不动'),
]
for i, (col, txt) in enumerate(items):
    xx = ox + 60 + (i % 2) * 460; yy = ly + (i // 2) * 17
    sv.append('<rect x="%.1f" y="%.1f" width="10" height="10" fill="%s"/>' % (xx, yy - 8, col))
    sv.append('<text x="%.1f" y="%.1f" fill="#c9d1d9" font-size="10" dominant-baseline="middle">%s</text>' % (xx + 15, yy, txt))
sv.append('<text x="%d" y="%.0f" fill="#8b949e" font-size="9">板框 x[0,3937] y[-3228,0] 固定未动; 从上到下 数据(A/LUT_A) → 控制(LATCH) → 电源(LEDP1); Q/R/RP 按 net 严格配对</text>' % (ox, PH - 12))
sv.append('</svg>')
open(out, 'w', encoding='utf-8').write('\n'.join(sv))
print('wrote', out, 'comps', len(comps))
