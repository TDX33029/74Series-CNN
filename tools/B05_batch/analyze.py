#!/usr/bin/env python3
"""分析 B05 导出数据包：生成基线、坐标系探测与汇报指标。
用法: python -I tools/B05_batch/analyze.py <板名>
"""
import json, sys, os
from collections import Counter

BOARD = sys.argv[1]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, 'tools', 'B05_batch', 'data')
bj = os.path.join(DATA, BOARD + '_board.json')
d = json.load(open(bj, encoding='utf-8'))
comps = d['comps']

# ---- outline ----
outline = d['outline']
polys = [o for o in outline if o.get('layer') == 11 and o.get('polygon')]
def poly_box(poly):
    # polygon = ['R', x1,y1, x2,y2, ...]
    nums = [v for v in poly if isinstance(v, (int, float))]
    xs = nums[0::2]; ys = nums[1::2]
    return (min(xs), min(ys), max(xs), max(ys))

# ---- component classification ----
def prefix(des):
    if des.startswith('LED'): return 'LED'
    if des.startswith('RP'): return 'RP'
    if des.startswith('U'): return 'U'
    if des.startswith('Q'): return 'Q'
    if des.startswith('R'): return 'R'
    if des.startswith('J'): return 'J'
    return des[:1]

cnt = Counter(prefix(c['des']) for c in comps)
layer_cnt = Counter((prefix(c['des']), c['layer']) for c in comps)

# ---- y-sign coordinate probe ----
def ysign(prefix_key):
    vals = [c['y'] for c in comps if prefix(c['des']) == prefix_key]
    if not vals: return '无', []
    mn, mx = min(vals), max(vals)
    if all(v >= 0 for v in vals): s = '全正(>=0)'
    elif all(v <= 0 for v in vals): s = '全负(<=0)'
    else: s = '正负混合'
    return s, [mn, mx]

jcomps = [c for c in comps if prefix(c['des']) == 'J']

# ---- LED pitch groups ----
leds = sorted([c for c in comps if prefix(c['des']) == 'LED'], key=lambda c: c['y'])
led_lines = []
for c in leds:
    led_lines.append((c['des'], c['x'], c['y'], c['layer'], c['rot']))
diffs = []
for i in range(1, len(leds)):
    diffs.append((leds[i]['des'], leds[i-1]['des'], round(leds[i]['y'] - leds[i-1]['y'], 2)))

# group by gap threshold: intra ~<=150, cross ~>150
groups = []
if leds:
    cur = [leds[0]]
    for i in range(1, len(leds)):
        gap = leds[i]['y'] - leds[i-1]['y']
        if gap > 150:
            groups.append(cur); cur = [leds[i]]
        else:
            cur.append(leds[i])
    groups.append(cur)

# ---- back SMD (Q/R/RP, layer 2) x range ----
back = [c for c in comps if prefix(c['des']) in ('Q', 'R', 'RP') and c['layer'] == 2]
back_x = [c['x'] for c in back]

# ---- netlist count ----
netdir = os.path.join(DATA, BOARD + '_netlist')
netfiles = sorted([f for f in os.listdir(netdir) if f.endswith('.net')]) if os.path.isdir(netdir) else []
net_stats = {}
for nf in netfiles:
    lines = open(os.path.join(netdir, nf), encoding='utf-8', errors='replace').read().splitlines()
    n_nets = sum(1 for l in lines if l.strip() == '(')
    net_stats[nf] = n_nets

# ---- report ----
out = []
out.append('=' * 70)
out.append('板: ' + BOARD)
out.append('uuid: ' + d['doc']['uuid'])
out.append('=' * 70)
out.append('[outline / 板框]')
for o in outline:
    if o.get('polygon'):
        mn = poly_box(o['polygon'])
        out.append('  layer=%s polygon=%s' % (o.get('layer'), o['polygon']))
        out.append('  板框尺寸: 宽=%s mil 高=%s mil (%.2f x %.2f mm)' % (
            round(mn[2]-mn[0],2), round(mn[3]-mn[1],2),
            (mn[2]-mn[0])*0.0254, (mn[3]-mn[1])*0.0254))
out.append('  矩形数(polygon): %d' % len(polys))
out.append('[器件] 总数 n=%d' % d['n'])
out.append('  U=%d LED=%d Q=%d R=%d RP=%d J=%d' % (
    cnt['U'], cnt['LED'], cnt['Q'], cnt['R'], cnt['RP'], cnt['J']))
out.append('  各层分布: %s' % dict((str(k),v) for k,v in sorted(layer_cnt.items())))
out.append('[焊盘] nPads=%d  pins合计=%d' % (d['nPads'], sum(len(c['pins']) for c in comps)))
out.append('[★坐标系探测: y符号与J的y值]')
for pk in ('U', 'LED', 'Q', 'R'):
    s, vals = ysign(pk)
    rng = ('y范围=[%.2f, %.2f]' % (vals[0], vals[1])) if vals else ''
    out.append('  %s: y符号=%s %s' % (pk, s, rng))
for c in jcomps:
    out.append('  %s: x=%.2f y=%.2f layer=%s rot=%s' % (
        c['des'], c['x'], c['y'], c['layer'], c['rot']))
out.append('[LED 节距分组] 共%d个, 按y升序(从下往上)' % len(leds))
for gi, g in enumerate(groups):
    out.append('  组%d: y=[%.2f .. %.2f] 个数=%d' % (
        gi+1, g[0]['y'], g[-1]['y'], len(g)))
    out.append('    成员: %s' % ', '.join('%s@%.0f' % (c['des'], c['y']) for c in g))
out.append('  相邻LED y差值(升序相邻):')
out.append('    %s' % ', '.join('%s→%s:%.1f' % (a,b,v) for a,b,v in diffs))
out.append('[背面SMD Q/R/RP (layer=2)] 共%d个' % len(back))
if back_x:
    out.append('  x范围: [%.2f, %.2f] mil (跨度 %.2f)' % (min(back_x), max(back_x), max(back_x)-min(back_x)))
out.append('[网表] 文件数=%d' % len(netfiles))
for nf, nn in net_stats.items():
    out.append('  %s: 网络数=%d' % (nf, nn))

report = '\n'.join(out)
print(report)

# ---- baseline file (fixed objects: LED/Q/R/RP/J + outline polygon) ----
bl = []
bl.append('B05 固定对象基线 - ' + BOARD + ' (阶段1重新导出, 坐标系探测)')
bl.append('uuid=' + d['doc']['uuid'])
bl.append('')
bl.append('## 板框 polygon (layer 11, 不许改)')
for o in polys:
    bl.append('layer=%s polygon=%s' % (o.get('layer'), o['polygon']))
bl.append('')
bl.append('## 排针 J (位置/焊盘/层绝对不动)')
for c in jcomps:
    bl.append('%s x=%s y=%s rot=%s layer=%s fp=%s pins=%d' % (
        c['des'], c['x'], c['y'], c['rot'], c['layer'], c['fp'], len(c['pins'])))
bl.append('')
bl.append('## LED (正面 layer1, 全部不动)')
for c in leds:
    bl.append('%s x=%s y=%s rot=%s layer=%s fp=%s' % (
        c['des'], c['x'], c['y'], c['rot'], c['layer'], c['fp']))
bl.append('')
bl.append('## Q (背面 layer2, 全部不动)')
for c in sorted([x for x in comps if prefix(x['des'])=='Q'], key=lambda x:x['des']):
    bl.append('%s x=%s y=%s rot=%s layer=%s fp=%s' % (
        c['des'], c['x'], c['y'], c['rot'], c['layer'], c['fp']))
bl.append('')
bl.append('## R (背面 layer2, 全部不动)')
for c in sorted([x for x in comps if prefix(x['des'])=='R'], key=lambda x:x['des']):
    bl.append('%s x=%s y=%s rot=%s layer=%s fp=%s' % (
        c['des'], c['x'], c['y'], c['rot'], c['layer'], c['fp']))
bl.append('')
bl.append('## RP (背面 layer2, 全部不动)')
for c in sorted([x for x in comps if prefix(x['des'])=='RP'], key=lambda x:x['des']):
    bl.append('%s x=%s y=%s rot=%s layer=%s fp=%s' % (
        c['des'], c['x'], c['y'], c['rot'], c['layer'], c['fp']))
bl.append('')
bl.append('## ★坐标系探测')
for pk in ('U', 'LED', 'Q', 'R'):
    s, vals = ysign(pk)
    bl.append('%s y符号=%s 范围=%s' % (pk, s, vals))
for c in jcomps:
    bl.append('%s y=%s' % (c['des'], c['y']))

blf = os.path.join(DATA, BOARD + '_baseline.txt')
open(blf, 'w', encoding='utf-8').write('\n'.join(bl) + '\n')
print('\n[基线已写入] ' + blf)
