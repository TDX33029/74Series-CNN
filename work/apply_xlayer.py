#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 xlayer_moves.json 里的背面件沿 +y 平移，写回 <组>_pcb_b<N>.json。

纪律（G4）：**必须同时设 X+Y**，所以这里把 x 原值一起写回，绝不只改 y。
纪律（G1）：改的是装箱定稿层，改完必须重跑 verify_layout.py 复核。
但为了不把已经布好的 40 多块计划全部作废，本脚本**只动这几块板的这几颗件**，
并在每块板输出里记录 `xlayer_moved` 清单，方便后续只重布受影响的网。

usage: apply_xlayer.py [--dry]
"""
import json
import os
import shutil
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
AUTH = os.path.join(ROOT, 'tools/split_rebuild_20261126/.work/auth')
MOVES = os.path.join(ROOT, '.work_route_20261205/xlayer_moves.json')


def pcb_path(m):
    b = m['board']                      # 形如 B06A_CONV2_b2
    grp, no = b.rsplit('_b', 1)
    if grp == 'B04':
        return os.path.join(AUTH, 'pcb_b%s.json' % no)
    return os.path.join(AUTH, '%s_pcb_b%s.json' % (grp, no))


def main():
    dry = '--dry' in sys.argv
    moves = json.load(open(MOVES, encoding='utf-8'))
    byp = {}
    for m in moves:
        byp.setdefault(pcb_path(m), []).append(m)
    for path, ms in byp.items():
        if not os.path.exists(path):
            print('!! 缺文件 %s' % path)
            continue
        d = json.load(open(path, encoding='utf-8'))
        # 结构：`parts` 列表，每项 {ref, kind, fp, layer, x, y, w, h, rot, col}
        arr = d.get('parts')
        if not isinstance(arr, list):
            print('!! %s 没有 parts 列表' % os.path.basename(path))
            continue
        touched = []
        for item in arr:
            for m in ms:
                if item.get('ref') == m['designator']:
                    old = (item.get('x'), item.get('y'))
                    # G4：X 和 Y 必须**同时**设，只设一个会造成严重错位
                    item['x'] = float(item.get('x')) + m.get('dx', 0)
                    item['y'] = float(item.get('y')) + m.get('dy', 0)
                    touched.append((item.get('layer'), m['designator'], old,
                                    (item['x'], item['y'])))
        if not touched:
            print('!! %s 里找不到这些件' % os.path.basename(path))
            continue
        print('%s:' % os.path.basename(path))
        for t in touched:
            print('   %-6s %-6s %s -> %s' % (t[0], t[1], t[2], t[3]))
        if dry:
            continue
        shutil.copy2(path, path + '.bak_xlayer')
        d['xlayer_moved'] = [{'ref': t[1],
                              'dx': next(m.get('dx', 0) for m in ms if m['designator'] == t[1]),
                              'dy': next(m.get('dy', 0) for m in ms if m['designator'] == t[1])}
                             for t in touched]
        json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('   已写 %s（备份 .bak_xlayer）' % os.path.basename(path))
    if not dry:
        print('\n下一步（必做）：')
        print('  1) verify_layout.py 复核这几块板（V1~V9）')
        print('  2) 重跑这几块板的布线（7200s）')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
