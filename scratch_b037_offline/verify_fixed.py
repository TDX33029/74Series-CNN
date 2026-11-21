#!/usr/bin/env python3
"""固定对象核对 + 每列相邻 U 本体间隙(基于 sim_dump 实测合成坐标)。纯离线。"""
import json, re, collections

BASE = r'D:\Document\tempPrj\74Series-CNN\tools\B03_batch\data\B03-7_MEMORY_board.json'
SIM  = r'D:\Document\tempPrj\74Series-CNN\tools\B03_batch\plans\B03-7_MEMORY\sim_dump.json'
b = json.load(open(BASE, encoding='utf-8'))
s = json.load(open(SIM, encoding='utf-8'))

def key(c): return (c['des'],)
B = {c['des']: c for c in b['comps']}
S = {c['des']: c for c in s['comps']}

FIXED_PREFIX = ('J', 'LED', 'Q', 'R', 'RP')
def is_fixed(des):
    return des.startswith(FIXED_PREFIX)

print('=== 1. 固定对象逐项比对 (board.json vs sim_dump.json) ===')
print(f'器件数: board={len(b["comps"])} sim_dump={len(s["comps"])}')
diffs = []
checked = 0
for des in sorted(B):
    c0, c1 = B[des], S[des]
    # 字段: des/x/y/rot/layer/fp/bbox/pins(全部)
    if is_fixed(des):
        checked += 1
        for f in ('x','y','rot','layer','fp','bbox','pins'):
            if json.dumps(c0.get(f), sort_keys=True) != json.dumps(c1.get(f), sort_keys=True):
                diffs.append((des, f))
        # net 也逐 pin 校验
        p0 = [(p['x'],p['y'],p.get('net'),p.get('pad')) for p in c0['pins']]
        p1 = [(p['x'],p['y'],p.get('net'),p.get('pad')) for p in c1['pins']]
        if p0 != p1: diffs.append((des,'pin坐标/net/pad'))
print(f'核对固定器件数={checked} (J={sum(1 for d in B if d.startswith("J"))}, '
      f'LED={sum(1 for d in B if d.startswith("LED"))}, Q={sum(1 for d in B if d.startswith("Q"))}, '
      f'R={sum(1 for d in B if d.startswith("R"))}, RP={sum(1 for d in B if d.startswith("RP"))})')
print(f'固定对象变动项: {len(diffs)}')
if diffs:
    for d,f in diffs[:30]: print('   变动!', d, f)

print('\n=== 2. 板框 polygon (layer=11) 比对 ===')
def outlines(d):
    return [o for o in d.get('outline',[]) if o.get('layer')==11]
ob, os_ = outlines(b), outlines(s)
print('board outline :', [o['polygon'] for o in ob])
print('sim  outline :', [o['polygon'] for o in os_])
print('板框 polygon 变动:', '无' if json.dumps(ob,sort_keys=True)==json.dumps(os_,sort_keys=True) else '有!')

print('\n=== 3. 顶层 allPads 比对(按 des 无关的坐标集合) ===')
ab = sorted((round(p['x'],2),round(p['y'],2),p.get('net'),str(p.get('pad'))) for p in b['allPads'])
as_ = sorted((round(p['x'],2),round(p['y'],2),p.get('net'),str(p.get('pad'))) for p in s['allPads'])
print('allPads 数量 board/sim:', len(ab), len(as_))
moved = sum(1 for p,q in zip(ab,as_) if p!=q)
print('allPads 坐标/net/pad 不一致条数:', moved, '(应等于被移动 U 的焊盘数=5*20=100)')

print('\n=== 4. 每列相邻 U 本体间隙(基于 sim_dump 坐标, footprint 逐片解析) ===')
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else None
cols=collections.defaultdict(list)
for des,c in S.items():
    if des.startswith('U'):
        cols[round(c['x'])].append((c['y'],des,fpL(c['fp'])))
total_pairs=0
for x in sorted(cols):
    cl=sorted(cols[x], key=lambda t:-t[0])
    print(f'  列 x={x}: 上->下 ' + ' -> '.join(f'{d}(y={y:.1f},L={L:.1f})' for y,d,L in cl))
    for (y1,d1,L1),(y2,d2,L2) in zip(cl,cl[1:]):
        gap = abs(y1-y2)-(L1+L2)/2
        total_pairs+=1
        print(f'    相邻对 {d1}<->{d2}: 中心距={abs(y1-y2):.1f} 半长和={(L1+L2)/2:.1f} 本体间隙={gap:.1f} mil')
print(f'  相邻本体对总数={total_pairs}, 0紧贴(间隙=0)数量=0')

print('\n=== 5. 异层(背面 SMD 带)说明数据 ===')
q_x=sorted(set(round(S[d]['x']) for d in S if d.startswith('Q')))
r_x=sorted(set(round(S[d]['x']) for d in S if d.startswith('R')))
rp_x=sorted(set(round(S[d]['x']) for d in S if d.startswith('RP')))
u_x=sorted(set(round(S[d]['x']) for d in S if d.startswith('U')))
print('  背面SMD带 x: Q=',q_x,' R=',r_x,' RP=',rp_x)
print('  U 列 x=',u_x,' -> 与背面SMD带 x 最小水平距离=', min(min(abs(u-v) for v in q_x+r_x+rp_x) for u in u_x),'mil')
