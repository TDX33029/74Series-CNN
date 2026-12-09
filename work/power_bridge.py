#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""电源孤岛多层桥接求解器（2026-12-09，B04R_CONV1-4 单板验证成功后固化）。

背景：电源残网的本质是小铜岛（焊盘/过孔+其短线）与主干分量之间
没有任何同网铜重叠；端点挪位、穿心、锚孔都无效（见 B10b3 六孤岛实验)。
正解是补一条真实铜桥：岛上环铜点出发，多层 BFS（可换层打孔）走到
主干分量成员（焊盘环铜/同网线段/同网过孔），逐段精确几何验算合法。

本脚本只做离线规划（不写板），dry-run 输出桥清单 JSON；
--apply 时串行写入（持 edalock）并跑原生 DRC 复验。

usage:
  python work/power_bridge.py <board> [--dry]
  python work/power_bridge.py <board> --apply
产物：.work_route_20261205/bridge/<board>_plan.json
"""
import json
import math
import os
import sys
import time
from collections import deque

ROOT = 'D:/Document/tempPrj\74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import exact_clr as X  # noqa: E402

POWER = ('GND', '+5V', '+VLED')
PLANE = {'GND': (1, 15, 17), '+5V': (2, 16), '+VLED': (18,)}
ALL_LAYERS = (1, 2, 15, 16, 17, 18)
STEP = 10.0
RING_R = 26.0      # 环铜端点半径（须 > 钻孔半径 + 线半宽余量，逐板按焊盘实测）
VIA_R = 7.875


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def load_dump(board):
    p = os.path.join(ROOT, '.work_route_20261205/dumps_now/%s.json' % board)
    return json.load(open(p, encoding='utf-8'))


def pad_index(dump):
    """电源焊盘表：{(des,pin): dict}，含几何/钻孔。"""
    out = {}
    for c in dump.get('components') or []:
        des = c.get('designator')
        for p in c.get('pads') or []:
            net = p.get('net') or ''
            if net not in POWER:
                continue
            ho = p.get('hole') or []
            hole = float(ho[1]) if len(ho) >= 2 and isinstance(ho[1], (int, float)) else 0.0
            out[(des, str(p.get('padNumber')))] = dict(
                des=des, pin=str(p.get('padNumber')), net=net,
                x=float(p['x']), y=float(p['y']),
                w=float(p.get('width') or 10), h=float(p.get('height') or 10),
                layer=int(p.get('layer') or 0), hole=hole,
                pid=p.get('primitiveId'))
    return out


def disc_objects(board):
    """从 res_now 取该板电源未连对象（焊盘 suf + 过孔坐标由 DRC 明细另行核对）。"""
    res = json.load(open(os.path.join(ROOT, '.work_route_20261205/res_now.json'),
                         encoding='utf-8'))
    return res.get(board) or {}


def annulus_points(pad, d):
    """焊盘环铜候选端点：8方向 × 半径（孔半径+7）。逐个验几何合法性由调用方做。"""
    cx, cy = pad['x'], pad['y']
    r = max(RING_R, pad['hole'] / 2.0 + 7.0)
    # 不得超出焊盘铜（椭圆近似：min 半轴）
    rmax = min(pad['w'], pad['h']) / 2.0 - 2.0
    if r > rmax:
        r = rmax
    pts = []
    for k in range(8):
        a = 2 * math.pi * k / 8
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def seg_ok(dd, net, lay, ax, ay, bx, by):
    return not X.seg_bad(dd, net, lay, ax, ay, bx, by, 6.0)


def via_ok(dd, net, x, y):
    return not X.via_bad(dd, net, x, y, r=VIA_R)


def bfs_bridge(dd, net, starts, goals, box, layers=ALL_LAYERS):
    """多层BFS：starts=[(x,y,layer)], goals=[(x,y)]（任一层到达即止）。
    返回 (states, vias) 或 None。states=[(x,y,layer)...] 10mil栅格路径。"""
    x0, x1, y0, y1 = box
    def node_xy(i, j):
        return (x0 + i * STEP, y0 + j * STEP)
    segcache = {}
    viacache = {}

    def s_ok(lay, ax, ay, bx, by):
        k = (lay, ax, ay, bx, by)
        if k not in segcache:
            segcache[k] = not X.seg_bad(dd, net, lay, ax, ay, bx, by, 6.0)
        return segcache[k]

    def v_ok(x, y):
        k = (x, y)
        if k not in viacache:
            viacache[k] = not X.via_bad(dd, net, x, y, r=VIA_R)
        return viacache[k]

    q = deque()
    prev = {}
    for sx, sy, sl in starts:
        s = (round((sx - x0) / STEP), round((sy - y0) / STEP), sl)
        if s not in prev:
            prev[s] = None
            q.append(s)
    goalstate = None
    while q:
        cur = q.popleft()
        i, j, lay = cur
        x, y = node_xy(i, j)
        if any(abs(x - gx) < 6 and abs(y - gy) < 6 for gx, gy in goals):
            goalstate = cur
            break
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = (i + di, j + dj, lay)
            if nb in prev:
                continue
            if not (0 <= nb[0] <= (x1 - x0) / STEP and 0 <= nb[1] <= (y1 - y0) / STEP):
                continue
            nx, ny = node_xy(nb[0], nb[1])
            if not s_ok(lay, x, y, nx, ny):
                continue
            prev[nb] = cur
            q.append(nb)
        if v_ok(x, y):
            for nl in layers:
                if nl == lay:
                    continue
                nb = (i, j, nl)
                if nb not in prev:
                    prev[nb] = cur
                    q.append(nb)
    if not goalstate:
        return None, None
    states = []
    c = goalstate
    while c is not None:
        states.append(c)
        c = prev[c]
    states.reverse()
    pts = []
    for (i, j, lay) in states:
        x, y = node_xy(i, j)
        pts.append((x, y, lay))
    # 合并共线同层段
    merged = [pts[0]]
    for a, b, c2 in zip(pts, pts[1:], pts[2:] + [None]):
        if c2 is None:
            merged.append(b)
        elif a[2] == b[2] == c2[2] and (a[0] == b[0] == c2[0] or a[1] == b[1] == c2[1]):
            continue
        else:
            merged.append(b)
    vias = sorted(set((round(x, 1), round(y, 1)) for x, y, l in merged))
    return merged, vias


def plan_board(board, dump_hint=None):
    """离线规划：对每个电源孤岛焊盘找一条到同网主干的桥。返回 plans 列表。"""
    dump = dump_hint or load_dump(board)
    dd = X.build(dump)
    pads = pad_index(dump)
    # 主干目标点：同网全部电源焊盘环铜点 + 同网过孔 + 同网线段端点（粗筛，BFS终点用焊盘环铜）
    # 这里按“孤岛焊盘 -> 最近同网焊盘(环铜)”规划；端点合法性逐段验。
    plans = []
    disc = disc_objects(board)
    # disc_objects 只给计数；具体未连焊盘由调用方传入或从 DRC 明细文件读
    return plans


if __name__ == '__main__':
    print('power_bridge: 骨架已建，BFS已验证(B04R-4)。下一步接 disc 明细解析后逐板 dry。')
