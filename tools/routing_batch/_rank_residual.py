#!/usr/bin/env python3
"""Rank all routed boards by authoritative final-DRC residual signal points."""
import glob
import json
import os
from collections import Counter

BASE = 'tools/routing_batch'
raw = json.load(open(os.path.join(BASE, 'data', 'board_index.json'), encoding='utf-8'))
boards = raw['boards'] if isinstance(raw, dict) else raw
PWR = {'GND', '+5V', '+VLED'}
# authoritative final DRC priority: rolledback (failed board) > second cleanup > cleanup > fix > chunks > plain
CANDS = ('_rolledback_drc.json', '_final_cleanup2_drc.json',
         '_final_cleanup_fix_drc.json', '_final_cleanup_drc.json',
         '_final_fix_drc.json', '_final_chunks_drc.json', '_final_drc.json')
st = json.load(open(os.path.join(BASE, 'applied_status.json'), encoding='utf-8'))

rows = []
for b in boards:
    if not isinstance(b, dict) or not b.get('needs_route'):
        continue
    n = b['board']
    before = b.get('signal_unconnected')
    d = os.path.join(BASE, 'applied', n)
    final = next((f for f in CANDS if os.path.exists(os.path.join(d, f))), None)
    after = None
    if final:
        x = json.load(open(os.path.join(d, final), encoding='utf-8'))
        after = sum(v for net, v in Counter(
            z.get('net') for z in x['violations']).items()
            if net and net not in PWR)
    if after is None:
        after = st.get(n, {}).get('signal_unconn_after')
    if after is None:
        after = before
    v = st.get(n, {})
    rows.append({'board': n, 'before': before, 'after': after,
                 'applied': v.get('nets_applied'),
                 'status': v.get('status', '未应用')})

rows.sort(key=lambda r: -(r['after'] or 0))
print('| 排名 | 板 | 终检残余信号未连接点 | 应用前 | 已应用网数 | 状态 |')
print('|---:|---|---:|---:|---:|---|')
for i, r in enumerate(rows, 1):
    print('| %d | %s | %s | %s | %s | %s |' % (
        i, r['board'], r['after'], r['before'], r['applied'] or '-', r['status']))
print('\nTOTAL boards', len(rows), 'sum residual', sum(r['after'] or 0 for r in rows))
