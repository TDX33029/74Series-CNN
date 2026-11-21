#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 B11-1_BUSFAB 完整阶段A+B 布局预览 SVG。纯离线。"""
import json, re, html

BASE = 'tools/B11_batch/plans/B11-1_BUSFAB'
dump = json.load(open(BASE + '/sim_dump.json', encoding='utf-8'))
layout = json.load(open(BASE + '/layout.json', encoding='utf-8'))


def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)


poly = next(o['polygon'] for o in dump['outline'] if o.get('polygon'))
BX0, BY1, BW, BH = float(poly[1]), float(poly[2]), float(poly[3]), float(poly[4])
sc = 0.30
ox, oy = 70, 55
W, H = int(BW * sc + 140), int(BH * sc + 120)


def tx(x):
    return ox + (x - BX0) * sc


def ty(y):
    return oy + (BY1 - y) * sc


out = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
    '<rect width="100%" height="100%" fill="#0d1117"/>',
    '<title>B11-1_BUSFAB 阶段A+B 布局预览</title>',
    f'<rect x="{tx(BX0):.1f}" y="{ty(BY1):.1f}" width="{BW*sc:.1f}" height="{BH*sc:.1f}" fill="none" stroke="#8b949e" stroke-width="2"/>',
    f'<text x="{tx(BX0+BW/2):.1f}" y="26" fill="#8b949e" font-size="16" text-anchor="middle">B11-1_BUSFAB  板框 3937 x 3228 mil（板框 / 排针 J 固定未动）</text>',
]

# U 本体（按列着色）
colcolors = ['#58a6ff', '#3fb950', '#d29922', '#bc8cff']
cols = {}
for c in dump['comps']:
    d = c['des']
    if d in layout and d.startswith('U'):
        cols.setdefault(round(float(c['x']), 1), []).append(d)
col_x_sorted = sorted(cols)

for c in dump['comps']:
    d = c['des']
    if d not in layout or not d.startswith('U'):
        continue
    L, Wd = fpLW(c['fp'])
    x, y, rot = float(c['x']), float(c['y']), float(c['rot'])
    bw, bh = (Wd, L) if abs(rot) % 180 == 90 else (L, Wd)
    ci = col_x_sorted.index(round(x, 1))
    col = colcolors[ci % len(colcolors)]
    out.append(f'<rect x="{tx(x-bw/2):.1f}" y="{ty(y+bh/2):.1f}" width="{bw*sc:.1f}" height="{bh*sc:.1f}" '
               f'fill="{col}33" stroke="{col}" stroke-width="1.2"/>')
    out.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#fff" font-size="10" text-anchor="middle" '
               f'dominant-baseline="middle">{html.escape(d)}</text>')

# 排针 J（固定）
for c in dump['comps']:
    d = c['des']
    if d.startswith('J') and not d.startswith('LED'):
        x, y = float(c['x']), float(c['y'])
        out.append(f'<rect x="{tx(x-60):.1f}" y="{ty(y+1580):.1f}" width="36" height="{3160*sc:.1f}" '
                   f'fill="#484f5855" stroke="#8b949e" stroke-width="1"/>')
        out.append(f'<text x="{tx(x-42):.1f}" y="{ty(y):.1f}" fill="#8b949e" font-size="11" '
                   f'text-anchor="end" transform="rotate(-90 {tx(x-42):.1f} {ty(y):.1f})">{html.escape(d)}</text>')

# LED（正面单列）
for c in dump['comps']:
    d = c['des']
    if d.startswith('LED') and d in layout:
        x, y = float(c['x']), float(c['y'])
        col = '#ffa657' if d == 'LEDP1' else '#f0883e'
        out.append(f'<rect x="{tx(x-14):.1f}" y="{ty(y+22):.1f}" width="28" height="{44*sc:.1f}" '
                   f'fill="{col}" stroke="#ffa657" stroke-width="0.8"/>')
        short = d[4:] if d.startswith('LED_') else d
        out.append(f'<text x="{tx(x-20):.1f}" y="{ty(y):.1f}" fill="#ffa657" font-size="7" '
                   f'text-anchor="end" dominant-baseline="middle">{html.escape(short)}</text>')

# Q/R/RP（背面）
for c in dump['comps']:
    d = c['des']
    if d in layout and d.startswith(('Q', 'R')):
        x, y = float(c['x']), float(c['y'])
        col = '#3fb950' if d.startswith('Q') else ('#bc8cff' if d.startswith('RP') else '#d29922')
        r = 4.2 if d.startswith('RP') else 3.2
        out.append(f'<circle cx="{tx(x):.1f}" cy="{ty(y):.1f}" r="{r}" fill="{col}"/>')

# 图例 / 列标注
out.append(f'<text x="{tx(3845):.1f}" y="{ty(-120):.1f}" fill="#ffa657" font-size="12" text-anchor="middle">LED×21 正面</text>')
out.append(f'<text x="{tx(3510):.1f}" y="{ty(-120):.1f}" fill="#3fb950" font-size="12" text-anchor="middle">Q/R/RP 背面</text>')
for ci, xc in enumerate(col_x_sorted):
    out.append(f'<text x="{tx(xc):.1f}" y="{ty(-3190):.1f}" fill="#8b949e" font-size="11" text-anchor="middle">C{ci+1} x={xc:.0f}</text>')
out.append('</svg>')

open(BASE + '/preview.svg', 'w', encoding='utf-8').write('\n'.join(out))
print('wrote preview.svg; U columns:', col_x_sorted, 'elements:', len(out))
