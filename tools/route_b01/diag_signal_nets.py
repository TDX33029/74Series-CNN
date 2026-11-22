#!/usr/bin/env python3
"""核查B01信号网走线覆盖,聚焦9个DRC未连接网。只读。"""
import sys, json
from collections import Counter
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

d = json.load(open('tools/route_b01/B01_power_done.json', encoding='utf-8'))
lines = d['copper']['lines']
cnt = Counter(l['net'] for l in lines)
pwr = {'GND', '+5V', '+VLED'}
sig_nets = {n for n in cnt if n not in pwr}
print('走线覆盖网数(信号)=', len(sig_nets), ' 电源=', {n: cnt.get(n, 0) for n in pwr})

# 9个DRC未连接信号网
t9 = ['RESULT_VALID_CLEAR_N', 'DONE', 'ERROR', 'RESULT_VALID', 'START',
      'TC11', 'TC4', 'TC_CARRY3', '$1N2388']
print('\n=== 9个DRC未连接信号网的走线情况 ===')
for k in t9:
    full = [n for n in cnt if (n == k or n.endswith('/' + k))]
    s = sum(cnt[n] for n in full)
    print('%-26s tracks=%-4d nets=%s' % (k, s, full))

# 统计所有信号网的焊盘数(从components的pads推)与走线覆盖
comps = d['components']
print('\ncomponents=', len(comps))
sample = comps[0]
print('comp keys=', list(sample.keys()))
