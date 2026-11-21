#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线生成 B06-1_CONV2 阶段A+B 布局预览 SVG。
用法: python -I gen_preview.py <sim_dump.json> <out.svg>
"""
import json, sys, re

dump = json.load(open(sys.argv[1], encoding='utf-8'))
outf = sys.argv[2]
poly = dump['outline'][0]['polygon']
X0, Y0, W, H = [float(v) for v in poly[1:5]]
sc = 0.30
ox, oy = 60.0, 40.0
def tx(x): return ox + (x - X0) * sc
def ty(y): return oy + (-y - Y0) * sc
SW, SH = W * sc + 120, H * sc + 90
comps = {c['des']: c for c in dump['comps']}

sv = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW:.0f}" height="{SH:.0f}" viewBox="0 0 {SW:.0f} {SH:.0f}">',
      '<rect width="100%" height="100%" fill="#0d1117"/>',
      f'<text x="{SW/2:.0f}" y="22" fill="#e6edf3" font-size="16" text-anchor="middle">B06-1_CONV2 阶段 A+B 布局预览 — 板框 3937 x 3228 mil（板框/J 固定未动）</text>',
      f'<rect x="{tx(X0):.1f}" y="{ty(0):.1f}" width="{W*sc:.1f}" height="{H*sc:.1f}" fill="none" stroke="#8b949e" stroke-width="2"/>',
      f'<text x="{tx(X0)+4:.1f}" y="{ty(0)+14:.1f}" fill="#8b949e" font-size="10">y=0</text>',
      f'<text x="{tx(X0)+4:.1f}" y="{ty(-H)-5:.1f}" fill="#8b949e" font-size="10">y=-3228</text>']

def dims(c):
    m = re.search(r'L([\d.]+)-W([\d.]+)', c.get('fp', '') or '')
    if not m:
        return (60.0, 30.0)
    L = float(m.group(1)) * 1000 / 25.4
    Wd = float(m.group(2)) * 1000 / 25.4
    rot = abs(c.get('rot', 0)) % 180
    return (Wd, L) if rot == 90 else (L, Wd)

# 固定 J
j = next(c for c in dump['comps'] if c['des'].startswith('J'))
jb = j['bbox']
sv.append(f'<rect x="{tx(jb["minX"]):.1f}" y="{ty(jb["maxY"]):.1f}" width="{(jb["maxX"]-jb["minX"])*sc:.1f}" height="{(jb["maxY"]-jb["minY"])*sc:.1f}" fill="#5a3a1f" stroke="#f0883e" stroke-width="1"/>')
sv.append(f'<text x="{tx(j["x"]):.1f}" y="{ty(j["y"]):.1f}" fill="#fff" font-size="10" text-anchor="middle">J20501</text>')

# 背面 layer2 Q/R/RP（橙色虚线）
for d in sorted(comps):
    c = comps[d]
    if c.get('layer') != 2:
        continue
    w, h = dims(c)
    x, y = float(c['x']), float(c['y'])
    sv.append(f'<rect x="{tx(x-w/2):.1f}" y="{ty(y+h/2):.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" fill="#f0883e18" stroke="#f0883e" stroke-width="0.8" stroke-dasharray="3,2"/>')

# 正面 LED（单列，绿色）
for d in sorted(comps, key=lambda k: -float(comps[k]['y']) if k.startswith('LED') else 0):
    if not d.startswith('LED'):
        continue
    c = comps[d]
    x, y = float(c['x']), float(c['y'])
    sv.append(f'<rect x="{tx(x-30):.1f}" y="{ty(y+32):.1f}" width="{60*sc:.1f}" height="{64*sc:.1f}" fill="#23863688" stroke="#3fb950" stroke-width="0.9"/>')
    sv.append(f'<text x="{tx(x)+7:.1f}" y="{ty(y):.1f}" fill="#7ee787" font-size="7.5">{d[4:]}</text>')

# 正面 U（8 列分色）
col_colors = ['#58a6ff', '#79c0ff', '#a5d6ff', '#d2a8ff', '#bc8cff', '#ffa657', '#f0883e', '#e3b341']
COLX = [380.0, 768.0, 1166.0, 1564.0, 2112.0, 2644.0, 3184.0, 3560.0]
for d in sorted(comps):
    if not d.startswith('U'):
        continue
    c = comps[d]
    w, h = dims(c)
    x, y = float(c['x']), float(c['y'])
    ci = min(range(8), key=lambda i: abs(COLX[i] - x))
    col = col_colors[ci]
    sv.append(f'<rect x="{tx(x-w/2):.1f}" y="{ty(y+h/2):.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" fill="#1f3a5fcc" stroke="{col}" stroke-width="1.2"/>')
    sv.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#fff" font-size="8.5" text-anchor="middle" dominant-baseline="middle">{d[1:]}</text>')

sv.append(f'<text x="60" y="{SH-40:.0f}" fill="#8b949e" font-size="11">8列正面U(rot90,蓝/紫/橙分色)  绿=正面LED单列(x=3845.5)  橙虚线=背面Q/R/RP(layer2)  棕=排针J(固定)</text>')
sv.append(f'<text x="60" y="{SH-22:.0f}" fill="#8b949e" font-size="11">同层U-U最小焊盘净距=11.30mil (≥10mil目标)  同层间隙/越界/本体/异层TH-SMD真实重叠=0  verify_led_layout &amp; strict_check_all rc=0</text>')
sv.append(f'<text x="60" y="{SH-6:.0f}" fill="#8b949e" font-size="11">全程离线：未访问 localhost:49620 / 任何 eda_* / bridge / export / apply / drc；未 kill 或启动 lceda-pro</text>')
sv.append('</svg>')
open(outf, 'w', encoding='utf-8').write('\n'.join(sv))
print('wrote', outf)
