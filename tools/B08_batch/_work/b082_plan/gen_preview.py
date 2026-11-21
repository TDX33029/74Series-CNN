#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 sim_dump.json 生成完整布局预览 SVG（离线，无 EDA）。"""
import json, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
ROOT = r'D:\Document\tempPrj\74Series-CNN'
D = json.load(open(ROOT + r'\tools\B08_batch\plans\B08-2_FC1\sim_dump.json', encoding='utf-8'))
comps = D['comps']
SC = 0.42; PAD = 40; W = int(3937*SC)+2*PAD; H = int(3228*SC)+2*PAD
def tx(x): return PAD + x*SC
def ty(y): return PAD + (-y)*SC
def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

out = []
out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
out.append('<rect width="100%" height="100%" fill="#0d1117"/>')
out.append('<text x="20" y="24" fill="#c9d1d9" font-size="16" font-family="monospace">B08-2_FC1 完整阶段A+B 布局预览 (U26 / LED21 / Q20 / R40 / RP1)</text>')
# 板框
out.append(f'<rect x="{tx(0):.1f}" y="{ty(0):.1f}" width="{3937*SC:.1f}" height="{3228*SC:.1f}" fill="#11161d" stroke="#6b7c8f" stroke-width="2"/>')
# 图例
legend = [('U (layer1, rot90)', '#4aa3ff'), ('LED (layer1)', '#ff9d42'), ('Q/R/RP (layer2 背面)', '#4fd18b'), ('J 排针(固定)', '#d2a8ff')]
for i,(t,c) in enumerate(legend):
    out.append(f'<rect x="{20+i*230}" y="{36}" width="14" height="14" fill="{c}" opacity="0.8"/>')
    out.append(f'<text x="{38+i*230}" y="{48}" fill="#c9d1d9" font-size="11" font-family="monospace">{t}</text>')

def color(c):
    d=c['des']
    if d.startswith('J'): return '#d2a8ff'
    if d.startswith('LED'): return '#ff9d42'
    if c.get('layer')==2: return '#4fd18b'
    return '#4aa3ff'

# 器件本体框
for c in comps:
    d = c['des']
    L, Wd = fpLW(c.get('fp'))
    rot = abs(float(c.get('rot',0)))%180
    if L:
        w,h = (Wd,L) if rot==90 else (L,Wd)
    else:
        # LED / R0402 / RP: 用焊盘跨度近似
        xs=[p['x'] for p in c['pins']]; ys=[p['y'] for p in c['pins']]
        w = (max(xs)-min(xs))+70 if xs else 60
        h = (max(ys)-min(ys))+70 if ys else 40
    x,y = float(c['x']), float(c['y'])
    rx,ry = tx(x-w/2), ty(y+h/2)
    rw,rh = w*SC, h*SC
    col = color(c)
    dash = ' stroke-dasharray="3,2"' if c.get('layer')==2 else ''
    out.append(f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{rw:.1f}" height="{rh:.1f}" fill="{col}" fill-opacity="0.20" stroke="{col}" stroke-width="1"{dash}/>')
    if d.startswith('U') or d.startswith('J') or d=='LEDP1':
        fs = 8 if d.startswith('U') else 9
        out.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="{col}" font-size="{fs}" font-family="monospace" text-anchor="middle">{d}</text>')

out.append('</svg>')
open(ROOT + r'\tools\B08_batch\plans\B08-2_FC1\preview.svg','w',encoding='utf-8').write('\n'.join(out))
print('preview.svg written, comps=',len(comps))
