#!/usr/bin/env python3
"""固定对象核对：比较 sim_dump.json 与原始 board.json 的排针J/板框/LED/Q/R/RP。
并校验 layout.json 只含 U 芯片、格式正确。纯离线。
"""
import json, sys

board = json.load(open(sys.argv[1], encoding='utf-8'))
dump = json.load(open(sys.argv[2], encoding='utf-8'))
layout = json.load(open(sys.argv[3], encoding='utf-8'))

bcomps = {c['des']: c for c in board['comps']}
dcomps = {c['des']: c for c in dump['comps']}
keys = ('x', 'y', 'rot', 'layer', 'fp')
diffs = []
fixed_n = 0
for des in sorted(bcomps):
    if des.startswith('U'):
        continue
    fixed_n += 1
    for k in keys:
        a, b = bcomps[des].get(k), dcomps[des].get(k)
        if a != b:
            diffs.append((des, k, a, b))
    # 焊盘坐标/网络逐项核对
    bp, dp = bcomps[des].get('pins', []), dcomps[des].get('pins', [])
    if len(bp) != len(dp):
        diffs.append((des, 'pins_count', len(bp), len(dp)))
    else:
        for pa, pb in zip(bp, dp):
            for k in ('x', 'y', 'net', 'pad', 'rot', 'rotation', 'n'):
                if pa.get(k) != pb.get(k):
                    diffs.append((des, 'pin.' + str(pa.get('n')) + '.' + k, pa.get(k), pb.get(k)))
                    break

print(f'固定对象数量(非U): {fixed_n}')
print(f'固定对象差异数: {len(diffs)}')
for d in diffs[:40]:
    print('  DIFF', d)

# 板框 polygon 核对
bo, do = board.get('outline', []), dump.get('outline', [])
outline_diff = bo != do
print(f'板框 outline 完全一致: {not outline_diff}')
if outline_diff:
    print('  board outline:', bo)
    print('  dump  outline:', do)

# layout.json 格式核对
bad = []
for des, v in layout.items():
    if not des.startswith('U'):
        bad.append((des, '非U芯片'))
    for k in ('x', 'y', 'rot', 'layer'):
        if k not in v:
            bad.append((des, '缺字段 ' + k))
print(f'layout.json 条目数: {len(layout)}, 格式异常: {len(bad)}')
for b in bad:
    print('  BAD', b)

# 结论
ok = (len(diffs) == 0) and (not outline_diff) and (len(bad) == 0)
print(f'\n固定对象核对结论: {"PASS — 排针J/板框/LED/Q/R/RP 全部未变更" if ok else "FAIL"}')
sys.exit(0 if ok else 1)
