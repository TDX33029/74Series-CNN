#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 B12-3_HOSTIO 完整布局预览 SVG（U列着色 + LED/Q/R/RP/J + 板框）。纯离线。"""
import json, re

DUMP = 'tools/B12_batch/plans/B12-3_HOSTIO/sim_dump.json'
OUT = 'tools/B12_batch/plans/B12-3_HOSTIO/preview.svg'
dump = json.load(open(DUMP, encoding='utf-8'))

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

poly = next(o['polygon'] for o in dump['outline'] if o.get('polygon'))
BX0, BY1, BW, BH = float(poly[1]), float(poly[2]), float(poly[3]), float(poly[4])
sc = 0.30; ox, oy = 60, 40
W, H = int(BW*sc+120), int(BH*sc+120)
def tx(x): return ox + (x-BX0)*sc
def ty(y): return oy + (BY1-y)*sc

out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
       '<rect width="100%" height="100%" fill="#0d1117"/>',
       '<title>B12-3_HOSTIO 阶段A+B 布局预览</title>',
       f'<rect x="{tx(BX0):.1f}" y="{ty(BY1):.1f}" width="{BW*sc:.1f}" height="{BH*sc:.1f}" fill="none" stroke="#8b949e" stroke-width="2"/>',
       f'<text x="{tx(1900):.1f}" y="{ty(60):.1f}" fill="#8b949e" font-size="16" text-anchor="middle">B12-3_HOSTIO  板框 3937 x 3228 mil（板框/J 固定未动）</text>']

# U 本体（2 列着色）
cols = {}
colcolors = ['#58a6ff', '#3fb950']
for c in dump['comps']:
    d = c['des']
    if not d.startswith('U'):
        continue
    L, Wd = fpLW(c['fp'])
    x, y, rot = float(c['x']), float(c['y']), float(c['rot'])
    bw, bh = (Wd, L) if abs(rot) % 180 == 90 else (L, Wd)
    cols.setdefault(round(x, 1), []).append(d)
    col = colcolors[sorted(cols).index(round(x, 1)) % len(colcolors)]
    out.append(f'<rect x="{tx(x-bw/2):.1f}" y="{ty(y+bh/2):.1f}" width="{bw*sc:.1f}" height="{bh*sc:.1f}" '
               f'fill="{col}33" stroke="{col}" stroke-width="1.4"/>')
    out.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#fff" font-size="12" text-anchor="middle" dominant-baseline="middle">{d}</text>')

# 排针 J（固定）
for c in dump['comps']:
    d = c['des']
    if d.startswith('J') and not d.startswith('LED'):
        x, y = float(c['x']), float(c['y'])
        out.append(f'<rect x="{tx(x-60):.1f}" y="{ty(y+1580):.1f}" width="36" height="{3160*sc:.1f}" fill="#484f5855" stroke="#8b949e" stroke-width="1"/>')
        out.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#8b949e" font-size="11" text-anchor="middle">{d}</text>')

# LED 正面（标签：短名）
for c in dump['comps']:
    d = c['des']
    if d.startswith('LED'):
        x, y = float(c['x']), float(c['y'])
        short = d.replace('LED_', '').replace('LED', 'P')
        col = '#f0883e' if not d.startswith('LEDP') else '#ff7b72'
        out.append(f'<rect x="{tx(x-14):.1f}" y="{ty(y+22):.1f}" width="28" height="{44*sc:.1f}" fill="{col}" stroke="#ffa657" stroke-width="0.8"/>')
        out.append(f'<text x="{tx(x-26):.1f}" y="{ty(y):.1f}" fill="#ffa657" font-size="7" text-anchor="end" dominant-baseline="middle">{short}</text>')

# Q / R / RP 背面
for c in dump['comps']:
    d = c['des']
    if d.startswith(('Q', 'RP')) or (d.startswith('R') and not d.startswith('RP')):
        x, y = float(c['x']), float(c['y'])
        if d.startswith('Q'):
            col, rr = '#3fb950', 4.0
        elif d.startswith('RP'):
            col, rr = '#bc8cff', 5.0
        else:
            col, rr = '#d29922', 2.5
        out.append(f'<circle cx="{tx(x):.1f}" cy="{ty(y):.1f}" r="{rr}" fill="{col}"/>')

out.append(f'<text x="{tx(3845):.1f}" y="{ty(-200):.1f}" fill="#ffa657" font-size="12" text-anchor="middle">LED x21 正面</text>')
out.append(f'<text x="{tx(3510):.1f}" y="{ty(-200):.1f}" fill="#3fb950" font-size="12" text-anchor="middle">Q20/R56/RP1 背面</text>')
for ci, xc in enumerate(sorted(cols)):
    out.append(f'<text x="{tx(xc):.1f}" y="{ty(-3200):.1f}" fill="#8b949e" font-size="11" text-anchor="middle">C{ci+1} x={xc:.0f}</text>')
out.append('</svg>')
open(OUT, 'w', encoding='utf-8').write('\n'.join(out))
print('wrote', OUT, len(cols), 'U columns')
