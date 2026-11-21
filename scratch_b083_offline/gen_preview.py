#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 B08-3_FC1 完整布局预览 SVG（U列着色 + LED/Q/R/RP/J + 板框）。纯离线。"""
import json, re, sys

dump = json.load(open('tools/B08_batch/plans/B08-3_FC1/sim_dump.json', encoding='utf-8'))
layout = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout.json', encoding='utf-8'))


def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)


poly = next(o['polygon'] for o in dump['outline'] if o.get('polygon'))
BX0, BY1, BW, BH = float(poly[1]), float(poly[2]), float(poly[3]), float(poly[4])
BX1, BY0 = BX0+BW, BY1-BH
sc = 0.30; ox, oy = 60, 40
W, H = int(BW*sc+120), int(BH*sc+120)
def tx(x): return ox + (x-BX0)*sc
def ty(y): return oy + (BY1-y)*sc

out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
       '<rect width="100%" height="100%" fill="#0d1117"/>',
       f'<title>B08-3_FC1 阶段A+B 布局预览</title>',
       f'<rect x="{tx(BX0):.1f}" y="{ty(BY1):.1f}" width="{BW*sc:.1f}" height="{BH*sc:.1f}" fill="none" stroke="#8b949e" stroke-width="2"/>',
       f'<text x="{tx(1900):.1f}" y="{ty(60):.1f}" fill="#8b949e" font-size="16" text-anchor="middle">B08-3_FC1  板框 3937 x 3228 mil（板框/J 固定未动）</text>']

# U 本体
cols = {}
colcolors = ['#58a6ff','#3fb950','#d29922','#bc8cff','#f778ba','#39c5cf','#ff7b72','#a5d6ff']
for c in dump['comps']:
    d = c['des']
    if d not in layout or not d.startswith('U'):
        continue
    L, Wd = fpLW(c['fp'])
    x, y, rot = float(c['x']), float(c['y']), float(c['rot'])
    bw, bh = (Wd, L) if abs(rot)%180==90 else (L, Wd)
    cols.setdefault(round(x,1), []).append(d)
    ci = sorted(cols).index(round(x,1))
    col = colcolors[ci % len(colcolors)]
    out.append(f'<rect x="{tx(x-bw/2):.1f}" y="{ty(y+bh/2):.1f}" width="{bw*sc:.1f}" height="{bh*sc:.1f}" '
               f'fill="{col}33" stroke="{col}" stroke-width="1.2"/>')
    out.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#fff" font-size="10" text-anchor="middle" dominant-baseline="middle">{d[1:]}</text>')

# 排针 J
for c in dump['comps']:
    if c['des'].startswith('J') and c['des'] in layout == False or (c['des'].startswith('J') and not c['des'].startswith('LED')):
        pass
for c in dump['comps']:
    d = c['des']
    if d.startswith('J') and not d.startswith('LED'):
        x, y = float(c['x']), float(c['y'])
        out.append(f'<rect x="{tx(x-60):.1f}" y="{ty(y+1580):.1f}" width="36" height="{3160*sc:.1f}" fill="#484f5855" stroke="#8b949e" stroke-width="1"/>')
        out.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#8b949e" font-size="11" text-anchor="middle">{d}</text>')

# LED（正面）
for c in dump['comps']:
    d = c['des']
    if d.startswith('LED') and d in layout:
        x, y = float(c['x']), float(c['y'])
        out.append(f'<rect x="{tx(x-14):.1f}" y="{ty(y+22):.1f}" width="28" height="{44*sc:.1f}" fill="#f0883e" stroke="#ffa657" stroke-width="0.8"/>')

# Q/R/RP（背面）
for c in dump['comps']:
    d = c['des']
    if d in layout and d.startswith(('Q','R')):
        x, y = float(c['x']), float(c['y'])
        col = '#3fb950' if d.startswith('Q') else ('#bc8cff' if d.startswith('RP') else '#d29922')
        out.append(f'<circle cx="{tx(x):.1f}" cy="{ty(y):.1f}" r="3.4" fill="{col}"/>')

out.append(f'<text x="{tx(3845):.1f}" y="{ty(-200):.1f}" fill="#ffa657" font-size="12" text-anchor="middle">LED×21 正面</text>')
out.append(f'<text x="{tx(3510):.1f}" y="{ty(-200):.1f}" fill="#3fb950" font-size="12" text-anchor="middle">Q/R/RP 背面</text>')
for ci, xc in enumerate(sorted(cols)):
    out.append(f'<text x="{tx(xc):.1f}" y="{ty(-3200):.1f}" fill="#8b949e" font-size="11" text-anchor="middle">C{ci+1} x={xc:.0f}</text>')
out.append('</svg>')
open('tools/B08_batch/plans/B08-3_FC1/preview.svg', 'w', encoding='utf-8').write('\n'.join(out))
print('wrote preview.svg', len(cols), 'U columns')
