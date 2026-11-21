#!/usr/bin/env python3
"""生成 B08-6_FC1 完整阶段A+B布局预览 SVG(参照 B07-1 样板风格)"""
import json, re
d = json.load(open('tools/B08_batch/plans/B08-6_FC1/sim_dump.json', encoding='utf-8'))
S = 0.22; OX = 24.0; OY = 24.0
def tx(x): return OX + float(x)*S
def ty(y): return OY - float(y)*S
def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

comp = {c['des']: c for c in d['comps']}
cat = lambda des: ('U' if des.startswith('U') else 'LED' if des.startswith('LED')
                   else 'Q' if des.startswith('Q') else 'RP' if des.startswith('RP')
                   else 'R' if des.startswith('R') else 'J')
COLOR = {'U':'#58a6ff','LED':'#f778ba','Q':'#bc8cff','R':'#3fb950','RP':'#3fb950','J':'#f0883e'}
o = []
o.append('<svg xmlns="http://www.w3.org/2000/svg" width="914" height="842" viewBox="0 0 914 842">')
o.append('<rect width="100%" height="100%" fill="#0d1117"/>')
o.append('<text x="24" y="16" fill="#e6edf3" font-size="14" font-weight="bold">B08-6_FC1 完整阶段A+B布局预览 (U分列 + LED分组 + 阻容背面) — 单位 mil</text>')
# 板框
o.append(f'<rect x="{tx(0):.1f}" y="{ty(0):.1f}" width="{3937.0079*S:.1f}" height="{3228.3465*S:.1f}" fill="#161b22" stroke="#8b949e" stroke-width="1.5"/>')
# J(用 bbox,固定未动)
for c in d['comps']:
    if cat(c['des']) == 'J':
        bb = c['bbox']
        x = tx(bb['minX']); y = ty(bb['maxY']); w = (bb['maxX']-bb['minX'])*S; h = (bb['maxY']-bb['minY'])*S
        o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#484f5855" stroke="{COLOR["J"]}" stroke-width="1.2"/>')
        o.append(f'<text x="{x+w/2:.1f}" y="{y+h/2:.1f}" fill="#ffa657" font-size="11" text-anchor="middle" dominant-baseline="middle" transform="rotate(-90 {x+w/2:.1f} {y+h/2:.1f})">J {c["des"]}</text>')

def body_wh(c, k):
    L, W = fpLW(c.get('fp'))
    rot = abs(float(c.get('rot', 0))) % 180
    if L is None:  # R0402 无 L-W 名,按 0402 英制本体 39.4x19.7mil
        L, W = 39.4, 19.7
    if rot == 90: return W*S, L*S
    return L*S, W*S

# U (正面层,带标签)
for c in [c for c in d['comps'] if cat(c['des']) == 'U']:
    w, h = body_wh(c, 'U'); cx, cy = tx(c['x']), ty(c['y'])
    o.append(f'<rect x="{cx-w/2:.1f}" y="{cy-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#1f3a5f88" stroke="{COLOR["U"]}" stroke-width="0.8"/>')
    o.append(f'<text x="{cx:.1f}" y="{cy:.1f}" fill="#c9d1d9" font-size="8" text-anchor="middle" dominant-baseline="middle">{c["des"]}</text>')
# LED (正面,单列,右侧标签)
for c in [c for c in d['comps'] if cat(c['des']) == 'LED']:
    w, h = body_wh(c, 'LED'); cx, cy = tx(c['x']), ty(c['y'])
    o.append(f'<rect x="{cx-w/2:.1f}" y="{cy-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#3a1f2f88" stroke="{COLOR["LED"]}" stroke-width="0.8"/>')
    o.append(f'<text x="861.9" y="{cy:.1f}" fill="#ff9bce" font-size="8" text-anchor="end" dominant-baseline="middle">{c["des"]}</text>')
# Q (背面)
for c in [c for c in d['comps'] if cat(c['des']) == 'Q']:
    w, h = body_wh(c, 'Q'); cx, cy = tx(c['x']), ty(c['y'])
    o.append(f'<rect x="{cx-w/2:.1f}" y="{cy-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#2a1f3a99" stroke="{COLOR["Q"]}" stroke-width="0.7"/>')
# R / RP (背面)
for c in [c for c in d['comps'] if cat(c['des']) in ('R','RP')]:
    w, h = body_wh(c, 'R'); cx, cy = tx(c['x']), ty(c['y'])
    o.append(f'<rect x="{cx-w/2:.1f}" y="{cy-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#1f3a2299" stroke="{COLOR[cat(c["des"])]}" stroke-width="0.6"/>')
# 图例
o.append('<text x="24" y="770" fill="#8b949e" font-size="10">图例：</text>')
legend = [
    (84, 776, COLOR['U'], 'U×18 正面 layer1 rot90 (6列)'),
    (344, 776, COLOR['LED'], 'LED×21 正面 layer1 rot0 (x=3846,节距122/跨组192)'),
    (604, 776, COLOR['Q'], 'Q×20 背面 layer2 (x=3535)'),
    (84, 792, COLOR['R'], 'R×40+RP1 背面 layer2 (x=3455/3615)'),
    (344, 792, COLOR['J'], 'J 排针×1 固定不动'),
]
for x, y, col, txt in legend:
    o.append(f'<rect x="{x}" y="{y}" width="10" height="10" fill="{col}"/>')
    o.append(f'<text x="{x+15}" y="{y+8}" fill="#c9d1d9" font-size="9" dominant-baseline="middle">{txt}</text>')
o.append('<text x="24" y="820" fill="#8b949e" font-size="9">板框 x[0,3937] y[-3228,0] 固定未动；从上往下=数据→控制→电源；Q/R/RP配对按网表net连通计算；全程离线规划</text>')
o.append('</svg>')
open('tools/B08_batch/plans/B08-6_FC1/preview.svg','w',encoding='utf-8').write('\n'.join(o))
print('wrote preview.svg lines=', len(o))
