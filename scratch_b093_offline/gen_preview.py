#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 B09-3_FC2 完整布局预览 SVG（U列着色 + LED/Q/R/RP/J + 板框）。纯离线。"""
import json, re

BASE = 'tools/B09_batch/plans/B09-3_FC2/'
dump = json.load(open(BASE + 'sim_dump.json', encoding='utf-8'))
layout = json.load(open(BASE + 'layout.json', encoding='utf-8'))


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


out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
       '<rect width="100%" height="100%" fill="#0d1117"/>',
       '<title>B09-3_FC2 阶段A+B 布局预览</title>',
       '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="#8b949e" stroke-width="2"/>' %
       (tx(BX0), ty(BY1), BW*sc, BH*sc),
       '<text x="%.1f" y="%.1f" fill="#8b949e" font-size="16" text-anchor="middle">B09-3_FC2  板框 3937 x 3228 mil（板框/J 固定未动）</text>' %
       (tx(1900), ty(60))]

cols = {}
colcolors = ['#58a6ff','#3fb950','#d29922','#bc8cff','#f778ba','#39c5cf','#ff7b72','#a5d6ff']
for c in dump['comps']:
    d = c['des']
    if d not in layout or not d.startswith('U'):
        continue
    L, Wd = fpLW(c['fp'])
    x, y, rot = float(c['x']), float(c['y']), float(c['rot'])
    bw, bh = (Wd, L) if abs(rot) % 180 == 90 else (L, Wd)
    cols.setdefault(round(x, 1), []).append(d)
    ci = sorted(cols).index(round(x, 1))
    col = colcolors[ci % len(colcolors)]
    out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s33" stroke="%s" stroke-width="1.2"/>' %
               (tx(x-bw/2), ty(y+bh/2), bw*sc, bh*sc, col, col))
    out.append('<text x="%.1f" y="%.1f" fill="#fff" font-size="10" text-anchor="middle" dominant-baseline="middle">%s</text>' %
               (tx(x), ty(y), d[1:]))

for c in dump['comps']:
    d = c['des']
    if d.startswith('J') and not d.startswith('LED'):
        x, y = float(c['x']), float(c['y'])
        out.append('<rect x="%.1f" y="%.1f" width="36" height="%.1f" fill="#484f5855" stroke="#8b949e" stroke-width="1"/>' %
                   (tx(x-60), ty(y+1580), 3160*sc))
        out.append('<text x="%.1f" y="%.1f" fill="#8b949e" font-size="11" text-anchor="middle">%s</text>' %
                   (tx(x), ty(y), d))

for c in dump['comps']:
    d = c['des']
    if d.startswith('LED') and d in layout:
        x, y = float(c['x']), float(c['y'])
        out.append('<rect x="%.1f" y="%.1f" width="28" height="%.1f" fill="#f0883e" stroke="#ffa657" stroke-width="0.8"/>' %
                   (tx(x-14), ty(y+22), 44*sc))

for c in dump['comps']:
    d = c['des']
    if d in layout and d.startswith(('Q', 'R')):
        x, y = float(c['x']), float(c['y'])
        col = '#3fb950' if d.startswith('Q') else ('#bc8cff' if d.startswith('RP') else '#d29922')
        out.append('<circle cx="%.1f" cy="%.1f" r="3.4" fill="%s"/>' % (tx(x), ty(y), col))

out.append('<text x="%.1f" y="%.1f" fill="#ffa657" font-size="12" text-anchor="middle">LED×21 正面</text>' %
           (tx(3845), ty(-200)))
out.append('<text x="%.1f" y="%.1f" fill="#3fb950" font-size="12" text-anchor="middle">Q/R/RP 背面</text>' %
           (tx(3510), ty(-200)))
for ci, xc in enumerate(sorted(cols)):
    out.append('<text x="%.1f" y="%.1f" fill="#8b949e" font-size="11" text-anchor="middle">C%d x=%.0f</text>' %
               (tx(xc), ty(-3200), ci+1, xc))
out.append('</svg>')
open(BASE + 'preview.svg', 'w', encoding='utf-8').write('\n'.join(out))
print('wrote preview.svg', len(cols), 'U columns')
