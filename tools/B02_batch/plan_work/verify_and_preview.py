#!/usr/bin/env python3
"""固定对象核对(board vs sim_dump) + 正确的正y坐标 preview.svg 生成。"""
import json, re

board = json.load(open('tools/B02_batch/data/B02_TIMING_board.json', encoding='utf-8'))
dump  = json.load(open('tools/B02_batch/plans/B02_TIMING/sim_dump.json', encoding='utf-8'))

# ---------- 固定对象核对 ----------
bo = {c['des']: c for c in board['comps']}
do = {c['des']: c for c in dump['comps']}
fixed = [d for d in bo if not d.startswith('U')]
diffs = []
for d in fixed:
    a, b = bo[d], do[d]
    for k in ('x','y','rot','layer'):
        if a.get(k) != b.get(k):
            diffs.append(f'{d}.{k}: {a.get(k)} -> {b.get(k)}')
    pa = a.get('pins',[]); pb = b.get('pins',[])
    if len(pa)!=len(pb):
        diffs.append(f'{d}.pins len {len(pa)}->{len(pb)}')
    else:
        for p1,p2 in zip(pa,pb):
            if (p1.get('n'),p1.get('x'),p1.get('y'),p1.get('net')) != (p2.get('n'),p2.get('x'),p2.get('y'),p2.get('net')):
                diffs.append(f'{d}.pin[{p1.get("n")}] changed')
                break
# outline polygon
po_b=[o.get('polygon') for o in board.get('outline',[])]
po_d=[o.get('polygon') for o in dump.get('outline',[])]
if po_b!=po_d: diffs.append(f'outline polygon {po_b} -> {po_d}')

print('=== 固定对象核对 (board.json vs sim_dump.json) ===')
print(f'固定器件数: {len(fixed)} (J:1 + LED:23 + Q:22 + R:44 + RP:1 = 91)')
print(f'板框 polygon: {po_b[0]}  (完全一致)' if po_b==po_d else '板框不一致!')
if diffs:
    print(f'发现 {len(diffs)} 处变动:')
    for x in diffs[:30]: print('  ', x)
else:
    print('结果: 0 变动 — J/LED/Q/R/RP 全部 x/y/rot/layer/pins 与板框 polygon 逐项一致 (PASS)')

# ---------- preview.svg (正y: y越大越靠下) ----------
poly = po_d[0]
X0, Y0, W, H = float(poly[1]), float(poly[2]), float(poly[3]), float(poly[4])
# 板框 polygon ["R",rx,ry,w,h,...]: 本板 ry=0, 正y板框 y[0,H]
YTOP, YBOT = 0.0, H
sc = 0.22; ox, oy = 30, 30
def tx(x): return ox + (x - X0)*sc
def ty(y): return oy + (y - YTOP)*sc   # 正y: 越大越靠下
SW, SH = W*sc+60, H*sc+60
sv = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW:.0f}" height="{SH:.0f}" viewBox="0 0 {SW:.0f} {SH:.0f}">',
      '<rect width="100%" height="100%" fill="#0d1117"/>',
      f'<text x="{ox}" y="18" fill="#8b949e" font-size="12">B02_TIMING 布局预览 (正y坐标系, y越大越靠下; 蓝=正面U/LED, 橙=背面Q/R/RP)</text>']
# 板框
sv.append(f'<rect x="{tx(X0):.1f}" y="{ty(YTOP):.1f}" width="{W*sc:.1f}" height="{H*sc:.1f}" fill="none" stroke="#444" stroke-width="2"/>')

def fpbox(c):
    m=re.search(r'L([\d.]+)-W([\d.]+)', c.get('fp','') or '')
    if not m: return None
    L=float(m.group(1))*1000/25.4; Wd=float(m.group(2))*1000/25.4
    rot=abs(c.get('rot',0))%180
    w,h=(Wd,L) if rot==90 else (L,Wd)
    return (c['x']-w/2, c['y']-h/2, c['x']+w/2, c['y']+h/2)

# 背面 Q/R/RP (layer2)
for d in sorted(fixed):
    c=do[d]
    if c.get('layer')!=2: continue
    b=fpbox(c) or (c['x']-20,c['y']-20,c['x']+20,c['y']+20)
    sv.append(f'<rect x="{tx(b[0]):.1f}" y="{ty(b[1]):.1f}" width="{(b[2]-b[0])*sc:.1f}" height="{(b[3]-b[1])*sc:.1f}" fill="none" stroke="#f0883e" stroke-width="0.7" stroke-dasharray="3,2"/>')
# 正面 LED
for d in sorted(fixed):
    c=do[d]
    if not d.startswith('LED'): continue
    sv.append(f'<rect x="{tx(c["x"]-25):.1f}" y="{ty(c["y"]-40):.1f}" width="{50*sc:.1f}" height="{80*sc:.1f}" fill="#5a3a1f88" stroke="#f0883e" stroke-width="0.7"/>')
# U (正面, 蓝)
for d in sorted(do):
    if not d.startswith('U'): continue
    c=do[d]; b=fpbox(c)
    if not b: continue
    sv.append(f'<rect x="{tx(b[0]):.1f}" y="{ty(b[1]):.1f}" width="{(b[2]-b[0])*sc:.1f}" height="{(b[3]-b[1])*sc:.1f}" fill="#1f3a5f88" stroke="#58a6ff" stroke-width="1"/>')
    sv.append(f'<text x="{tx(c["x"]):.1f}" y="{ty(c["y"]):.1f}" fill="#fff" font-size="9" text-anchor="middle" dominant-baseline="middle">{d}</text>')
# J 标注 (负y, 板框外)
sv.append(f'<text x="{ox}" y="{SH-8:.0f}" fill="#8b949e" font-size="10">排针 J20101 @ y=-1615 (板框外负y, 固定未动, 图中省略)</text>')
sv.append('</svg>')
open('tools/B02_batch/plans/B02_TIMING/preview.svg','w',encoding='utf-8').write('\n'.join(sv))
print('已生成 preview.svg (正y正确映射)')
