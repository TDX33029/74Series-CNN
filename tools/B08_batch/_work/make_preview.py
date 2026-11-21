#!/usr/bin/env python3
"""从 sim_dump 生成 preview.svg (纯离线)。"""
import json, sys
p=sys.argv[1]; out=sys.argv[2]
d=json.load(open(p,encoding='utf-8'))
comps=d['comps']
# y 向下为负 -> SVG y = -y
def sy(y): return -float(y)
W,H=3937.0079,3228.3465
pad=60; scale=0.22
Wsvg=int(W*scale)+2*pad; Hsvg=int(H*scale)+2*pad
def X(x): return pad+float(x)*scale
def Y(y): return pad+sy(y)*scale
s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wsvg}" height="{Hsvg}" viewBox="0 0 {Wsvg} {Hsvg}">',
   '<rect width="100%" height="100%" fill="#fafafa"/>',
   f'<rect x="{X(0)}" y="{Y(0)}" width="{W*scale}" height="{H*scale}" fill="#ffffff" stroke="#333" stroke-width="1.5"/>',
   '<text x="10" y="20" font-size="13" fill="#333">B08-4_FC1 布局预览 (U蓝 LED红 Q/R/RP绿 J黑)</text>']
# J
for c in comps:
    if c['des'].startswith('J') and not c['des'].startswith('LED'):
        s.append(f'<circle cx="{X(c["x"])}" cy="{Y(c["y"])}" r="3" fill="#000"/>')
        s.append(f'<text x="{X(c["x"])+5}" y="{Y(c["y"])-5}" font-size="9" fill="#000">{c["des"]}</text>')
# U
for c in comps:
    if c['des'].startswith('U'):
        s.append(f'<rect x="{X(c["x"])-3}" y="{Y(c["y"])-8}" width="6" height="16" fill="#3b82f6" opacity="0.85"/>')
# LED
for c in comps:
    if c['des'].startswith('LED'):
        s.append(f'<circle cx="{X(c["x"])}" cy="{Y(c["y"])}" r="3.2" fill="#ef4444"/>')
# Q/R/RP
for c in comps:
    dd=c['des']
    if dd.startswith('Q') or (dd.startswith('R') and not dd.startswith('RP')) or dd.startswith('RP'):
        col='#16a34a' if dd.startswith('Q') else ('#a855f7' if dd.startswith('RP') else '#f59e0b')
        s.append(f'<circle cx="{X(c["x"])}" cy="{Y(c["y"])}" r="2" fill="{col}"/>')
s.append('</svg>')
open(out,'w',encoding='utf-8').write('\n'.join(s))
print('wrote',out,'components',len(comps))
