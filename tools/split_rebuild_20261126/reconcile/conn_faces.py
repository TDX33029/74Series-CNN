#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""连接器网表分配：按「书页」几何模型，替换旧的 conn_pinmap.py。

物理模型（用户 2026-12-05 明确，唯一规则）：
  一片纸 = 一块板：正面 = 第(2N-1)面，反面 = 第(2N)面。
  第1叶在最上面，第2叶在下面，**第2面贴着第3面**。
  胶装去掉、一叶一叶摞起来，四边对齐 ⇒ 两张贴着的纸，同一个位置的焊盘
  必须挂着同一个网（不镜像、不旋转、不偏移）。

于是每一道接缝只占一个面：
  板 N 的反面(L2) 承载 与板 N+1 的接缝
  板 N 的正面(L1) 承载 与板 N-1 的接缝
  首板只有反面、末板只有正面。

同一个面有两个连接器（一个靠胶装、一个靠外侧）。接缝网按物理槽位顺序
（先靠胶装那一端的第 1 行、第 2 行，再往靠外侧推进）依次填入：
  前 50 个网 -> 靠胶装那一端的连接器，其余 -> 靠外侧那一端的连接器。

关键：分配按**焊盘坐标**，不按引脚号。L2 连接器的奇偶行与 L1 相反
（K73），按引脚号抄过去会整体错开一行 220.5 mil。

usage:
  conn_faces.py --build .work/auth/B05A_POOL1_build.json \
                --pads work/B05A_pads.json [--write-csv work/B05_conn_target.csv]
"""
from __future__ import annotations

import argparse
import csv
import json

POWER = ['GND', 'GND', 'GND', 'GND', '+5V', '+5V', '+5V', '+5V', '+VLED', '+VLED']
PER_CONN = 50


def slots_of(conn):
    """物理槽位顺序：先按 x 升序，同一列按 y 升序（下层同理，行序天然对齐）。"""
    return sorted(conn['pads'], key=lambda p: (round(p['x'], 2), round(p['y'], 2)))


def face_conns(conns, layer):
    """返回该面两个连接器，按「靠胶装端 / 靠外侧端」排序（y 小的一侧在前）。

    板与板之间不靠 y 的绝对值区分命名，只按焊盘行位置排序：
    两个连接器一个在 y 小的那一端、一个在 y 大的那一端。
    """
    got = [c for c in conns if c['layer'] == layer]
    got.sort(key=lambda c: sum(p['y'] for p in c['pads']) / len(c['pads']))
    return got


def allocate(build):
    """每块板：L1 = 与上一块的接缝，L2 = 与下一块的接缝。"""
    out = {}
    for i, b in enumerate(build['boards']):
        faces = {}
        if b.get('seam_up'):
            faces[1] = sorted(b['seam_up'])
        if b.get('seam_dn'):
            faces[2] = sorted(b['seam_dn'])
        out[b['board']] = faces
    return out


def assign_face(nets, conns, face_name):
    """把该面的接缝网填进两个连接器的物理槽位，返回 {designator: {pin: net}}。"""
    if len(nets) > PER_CONN * len(conns):
        raise SystemExit('%s: %d 个网超过 %d 个连接器容量' % (face_name, len(nets), len(conns)))
    result = {}
    idx = 0
    for ci, c in enumerate(conns):
        slots = slots_of(c)
        m = {}
        for s, pad in enumerate(slots):
            if s < len(POWER):
                m[pad['padNumber']] = POWER[s]
            elif ci == 0 and idx < len(nets):
                m[pad['padNumber']] = nets[idx]
                idx += 1
            elif ci > 0 and idx < len(nets):
                m[pad['padNumber']] = nets[idx]
                idx += 1
            else:
                m[pad['padNumber']] = ''
        result[c['designator']] = m
    if idx != len(nets):
        raise SystemExit('%s: 只填了 %d/%d 个网' % (face_name, idx, len(nets)))
    return result


def pad_net_map(conns, per_conn):
    """{(x,y): net} 只取信号槽位，用来做焊盘级对位复核。"""
    out = {}
    for c in conns:
        m = per_conn[c['designator']]
        for pad in c['pads']:
            if pad['padNumber'] in m and m[pad['padNumber']]:
                out[(round(pad['x'], 2), round(pad['y'], 2))] = m[pad['padNumber']]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', required=True)
    ap.add_argument('--pads', required=True, help='各连接器焊盘表（EDA 导出）')
    ap.add_argument('--write-json', default='')
    ap.add_argument('--write-csv', default='')
    a = ap.parse_args()

    build = json.load(open(a.build, encoding='utf-8'))
    pads = json.load(open(a.pads, encoding='utf-8'))       # {board: [conn,...]}
    alloc = allocate(build)

    target = {}
    for b in build['boards']:
        no = b['board']
        conns = pads[str(no)]
        faces = alloc[no]
        board_t = {}
        for layer, nets in faces.items():
            cs = face_conns(conns, layer)
            if len(cs) != 2:
                raise SystemExit('板%d 第%d面有 %d 个连接器，应为 2 个' % (no, layer, len(cs)))
            board_t.update(assign_face(nets, cs, '板%d 第%d面' % (no, layer)))
        target[no] = dict(per_conn=board_t, nets={k: v for k, v in faces.items()})

    # ---- 焊盘级复核：第2面 vs 第3面，同坐标必须同网 ----
    print('=' * 78)
    print('焊盘级对位复核（第2面 贴 第3面，同坐标同网）')
    print('=' * 78)
    ok_all = True
    for i in range(1, build['n_boards']):
        up = pad_net_map(face_conns(pads[str(i)], 2), target[i]['per_conn'])
        dn = pad_net_map(face_conns(pads[str(i + 1)], 1), target[i + 1]['per_conn'])
        common = set(up) & set(dn)
        same = sum(1 for p in common if up[p] == dn[p])
        only_up = len(set(up) - set(dn))
        only_dn = len(set(dn) - set(up))
        ok = not only_up and not only_dn and same == len(common)
        ok_all &= ok
        print('  板%d 第2面 (%d 焊盘) || 板%d 第3面 (%d 焊盘):  同坐标 %d, 同网 %d, '
              '仅左 %d, 仅右 %d  %s'
              % (i, len(up), i + 1, len(dn), len(common), same, only_up, only_dn,
                 'PASS' if ok else 'FAIL'))
        if not ok:
            for p in sorted(set(up) - set(dn))[:4]:
                print('     仅左 %s -> %s' % (p, up[p]))
            for p in sorted(set(dn) - set(up))[:4]:
                print('     仅右 %s -> %s' % (p, dn[p]))
            for p in sorted(common):
                if up[p] != dn[p]:
                    print('     网不同 %s: 左 %s / 右 %s' % (p, up[p], dn[p]))
                    break
    print()
    print('结论：%s' % ('全部接缝焊盘级对位一致' if ok_all else '存在不一致，见上'))

    if a.write_json:
        json.dump(target, open(a.write_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('写出 %s' % a.write_json)
    if a.write_csv:
        with open(a.write_csv, 'w', encoding='utf-8', newline='') as fh:
            w = csv.writer(fh)
            w.writerow(['board', 'designator', 'pin', 'net'])
            for no in sorted(target):
                for d, m in sorted(target[no]['per_conn'].items()):
                    for pin in sorted(m, key=lambda x: int(x)):
                        w.writerow([no, d, pin, m[pin]])
        print('写出 %s' % a.write_csv)
    return 0 if ok_all else 1


if __name__ == '__main__':
    raise SystemExit(main())
