#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B09-2_FC2 离线解析：列出全部 U 的封装/本体长宽/排针理想y/网络，供阶段A规划。"""
import json, re, math, collections, sys

BOARD = 'tools/B09_batch/data/B09-2_FC2_board.json'
b = json.load(open(BOARD, encoding='utf-8'))
CS = {c['des']: c for c in b['comps']}
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3', ''}

def fpL(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return float(m.group(1)) * 1000 / 25.4 if m else 0.0

def fpW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return float(m.group(2)) * 1000 / 25.4 if m else 0.0

# 排针 J
j = next(c for c in b['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'] not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n, v in net_y.items()}

U = sorted([d for d in CS if d.startswith('U')])
print('=== U 总数:', len(U), '===')
print('%-8s %-45s %7s %7s %8s %8s %5s %4s %s' % (
    'des', 'fp', 'L(mil)', 'W(mil)', 'x', 'y', 'rot', 'npin', 'ideal_y(J)'))
rows=[]
for d in U:
    c=CS[d]
    jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal = sum(net_y[n] for n in jn)/len(jn) if jn else None
    rows.append((d,c['fp'],fpL(c['fp']),fpW(c['fp']),c['x'],c['y'],c['rot'],len(c['pins']),ideal,len(jn)))
    print('%-8s %-45s %7.1f %7.1f %8.1f %8.1f %5s %4d %s (Jnet=%d)' % (
        d,c['fp'][:45],fpL(c['fp']),fpW(c['fp']),c['x'],c['y'],c['rot'],len(c['pins']),
        ('%.1f'%ideal) if ideal is not None else 'None', len(jn)))

# 按封装类型分组统计
print('\n=== 按 footprint 分组 ===')
g=collections.defaultdict(list)
for d,c in CS.items():
    if d.startswith('U'): g[c['fp']].append(d)
for fp,ds in sorted(g.items(), key=lambda kv:-len(kv[1])):
    print('%-48s x%d L=%.1f W=%.1f : %s' % (fp[:48],len(ds),fpL(fp),fpW(fp),' '.join(sorted(ds))))

# 按 ideal_y 排序（用于列内/列间排序）
print('\n=== U 按排针理想y 从上(大)到下(小) ===')
for r in sorted(rows,key=lambda t:-(t[8] if t[8] is not None else -99999)):
    print('  %-8s ideal=%9s Jnet=%2d L=%6.1f  %s' % (
        r[0], ('%.1f'%r[8]) if r[8] is not None else 'None', r[9], r[2], r[1][:40]))

# 每个 U 的引脚网络（用于强连接分析）
print('\n=== U 引脚网络明细 ===')
for d in U:
    nets=[(p['n'],p['net']) for p in CS[d]['pins']]
    print('%-8s: %s' % (d, ' '.join('%s=%s'%(n,nt) for n,nt in nets)))

# 分类计数
cnt=collections.Counter()
for d in CS:
    if d.startswith('LED'): cnt['LED']+=1
    elif d.startswith('RP'): cnt['RP']+=1
    elif d.startswith('Q'): cnt['Q']+=1
    elif d.startswith('R'): cnt['R']+=1
    elif d.startswith('U'): cnt['U']+=1
    elif d.startswith('J'): cnt['J']+=1
    else: cnt['other:'+d]+=1
print('\n=== 分类计数:',dict(cnt),'===')
