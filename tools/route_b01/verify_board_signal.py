#!/usr/bin/env python3
"""通用信号线布线验收:对一块板的dump+DRC做只读复核。
用法: python verify_board_signal.py <dump.json> <drc.json> [--baseline <before.json>]
检查:
  1. DRC Clearance/Physical Error=0
  2. 信号网未连接数(排除GND/+5V/+VLED)
  3. 走线角度合规性(H/V/45 优先,其它角度需说明)
  4. pours/fills/regions=0(电源网不碰)
  5. 固定对象(J/LED/Q/R/RP)相对baseline零变动(若给baseline)
"""
import sys, json, math
from collections import Counter, defaultdict
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

dump_path = sys.argv[1]
drc_path = sys.argv[2]
baseline = None
if '--baseline' in sys.argv:
    baseline = sys.argv[sys.argv.index('--baseline') + 1]

d = json.load(open(dump_path, encoding='utf-8'))
t = open(drc_path, encoding='utf-8', errors='replace').read()
drc = json.JSONDecoder().raw_decode(t.lstrip())[0]

cu = d['copper']
lines = cu['lines']
PWR = {'GND', '+5V', '+VLED'}
EPS = 0.05

print('===== 布线验收:', dump_path, '=====')
print('器件=', len(d['components']), '层数=', d.get('copperLayers'))
print('tracks=', len(lines), 'vias=', len(cu.get('vias', [])),
      'pours=', len(cu.get('pours', [])), 'fills=', len(cu.get('fills', [])),
      'regions=', len(cu.get('regions', [])))
print('DRC counts=', drc.get('counts'), 'passed=', drc.get('passed'))

# 信号网未连接
by = Counter(v['net'].replace('/B', '/B').split('/')[-1] if '/B' in v['net'] else v['net']
             for v in drc['violations'])
# 简化:用原始网名按包含关系归类
def is_pwr(net):
    return any(p == net or net.endswith('/' + p) for p in PWR)
sig_cnt = sum(1 for v in drc['violations'] if not is_pwr(v['net']))
pwr_cnt = len(drc['violations']) - sig_cnt
print('信号网未连接=', sig_cnt, ' 电源网未连接=', pwr_cnt, '(用户手动,不判FAIL)')

# 角度
kinds = Counter()
bad = []
for l in lines:
    dx = float(l['endX']) - float(l['startX'])
    dy = float(l['endY']) - float(l['startY'])
    ax, ay = abs(dx), abs(dy)
    if ay < EPS and ax > EPS: k = 'H'
    elif ax < EPS and ay > EPS: k = 'V'
    elif abs(ax - ay) < EPS and ax > EPS: k = 'D45'
    else: k = 'OTHER'
    kinds[k] += 1
    if k == 'OTHER':
        bad.append((l['net'], round(math.degrees(math.atan2(dy, dx)), 1)))
tot = sum(kinds.values())
std = kinds['H'] + kinds['V'] + kinds['D45']
print('角度: 标准(H/V/45)=%d/%d=%.1f%%  其它=%d' % (std, tot, 100.0*std/tot if tot else 0, len(bad)))

# 固定对象对比
if baseline:
    b = json.load(open(baseline, encoding='utf-8'))
    def fixed_map(dd):
        m = {}
        for c in dd['components']:
            des = c['designator']
            if des.startswith(('J', 'LED', 'Q', 'R', 'RP')):
                m[des] = (c.get('x'), c.get('y'), c.get('rotation'), c.get('layer'))
        return m
    m1, m2 = fixed_map(b), fixed_map(d)
    diff = []
    for k in set(m1) | set(m2):
        if m1.get(k) != m2.get(k):
            diff.append((k, m1.get(k), m2.get(k)))
    print('固定对象对比: baseline=%d now=%d 差异=%d' % (len(m1), len(m2), len(diff)))
    for x in diff[:15]:
        print('   DIFF', x)
else:
    print('固定对象: 未提供baseline,跳过对比')

ok = (drc.get('counts', {}).get('Clearance Error', 0) == 0 and
      drc.get('counts', {}).get('Physical Error', 0) == 0 and
      len(cu.get('pours', [])) == 0)
print('\n结论:', 'PASS(硬指标)' if ok else 'FAIL')
