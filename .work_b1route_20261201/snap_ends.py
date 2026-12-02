#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把网格路径的首尾端点精确吸附到焊盘中心，保证 EDA 判连通。

根因（实测铁证）：
  v21 计划的 7494 个端点里 0 个落在焊盘中心（4mil 网格天然偏 2~4mil）。
  离线验证器用"点在焊盘内"判定 -> 通过；EDA 要求端点精确重合 -> 全部不连通，
  于是 EDA 自动补碎段，板上一片弯弯绕绕。

修法：
  对每条路径链，只处理两个自由端：
    1. 自由端若在焊盘中心附近 -> 替换为精确焊盘中心
    2. 替换后若首段不再合法（H/V/45）-> 在焊盘中心与下一个点之间插入一个
       45° 或正交的中间点，使所有段合法
    3. 中间顶点一律不动（保持原路径拓扑与净空）
"""
import json, io, sys, math, collections, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
from verify_plan import pt_pad_dist

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
ELL = 1e-6


def legal(x1, y1, x2, y2):
    ax, ay = abs(x2-x1), abs(y2-y1)
    return ax < ELL or ay < ELL or abs(ax-ay) < ELL


def fix_end(anchor, nxt, pin):
    """让 anchor(精确焊盘中心) -> ... -> nxt 的首段合法。
    返回要插入的中间点列表（可能为空）。"""
    ax, ay = anchor
    nx, ny = nxt
    if legal(ax, ay, nx, ny):
        return []
    # 插入一个点 M，使 anchor->M 与 M->nxt 都合法
    dx, dy = nx-ax, ny-ay
    adx, ady = abs(dx), abs(dy)
    cands = []
    d = min(adx, ady)
    if d > ELL:
        sx, sy = math.copysign(d, dx), math.copysign(d, dy)
        cands.append((ax+sx, ay+sy))          # 先 45°
        cands.append((nx-sx, ny-sy))          # 后 45°
    cands.append((nx, ay))                    # 先水平
    cands.append((ax, ny))                    # 先垂直
    for m in cands:
        if (legal(ax, ay, m[0], m[1]) and legal(m[0], m[1], nx, ny)
                and (abs(m[0]-ax) > ELL or abs(m[1]-ay) > ELL)
                and (abs(m[0]-nx) > ELL or abs(m[1]-ny) > ELL)):
            return [m]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--plan', default=A + r'\b1_plan_v21.json')
    ap.add_argument('--out', default=A + r'\b1_plan_exact_end.json')
    ap.add_argument('--tol', type=float, default=12.0)
    a = ap.parse_args()

    model = json.load(io.open(a.model, encoding='utf-8'))
    plan = json.load(io.open(a.plan, encoding='utf-8'))
    dcn = json.load(io.open(A + r'\b1_dump_moved.json', encoding='utf-8',
                            errors='replace').read()[0:0] or io.StringIO('{}')) if False else None

    pads = collections.defaultdict(list)
    for c in model['components']:
        for p in c['pads']:
            if p['net']:
                pads[p['net']].append(dict(des=c['designator'],
                                           pad=str(p['padNumber']),
                                           x=float(p['x']), y=float(p['y']),
                                           layer=p['layer'], shape=p['shape']))

    def nearest(net, x, y):
        best, bd = None, 1e9
        for p in pads.get(net, ()):
            d = math.hypot(x-p['x'], y-p['y'])
            if d < bd:
                bd, best = d, p
        return (best, bd) if best is not None and bd <= a.tol else (None, bd)

    snapped = 0
    inserted = 0
    failed_ends = 0
    out = []

    for e in plan:
        net = e['net']
        if e.get('failed') or not e['lines']:
            out.append(e)
            continue
        # 按层分组，把每层线段连成链
        by_layer = collections.defaultdict(list)
        for l in e['lines']:
            by_layer[l['Layer']].append([l['X1'], l['Y1'], l['X2'], l['Y2']])
        new_lines = []
        for ly, segs in by_layer.items():
            # 用端点计数找自由端（出现1次的是链首尾）
            cnt = collections.Counter()
            for s in segs:
                cnt[(round(s[0],3), round(s[1],3))] += 1
                cnt[(round(s[2],3), round(s[3],3))] += 1
            free_pts = [p for p, c in cnt.items() if c == 1]
            # 对每个自由端尝试吸附
            shifts = {}
            for (fx, fy) in free_pts:
                pd, d = nearest(net, fx, fy)
                if pd is not None and d > 0.001:
                    shifts[(round(fx,3), round(fy,3))] = (pd['x'], pd['y'])
            # 应用：逐段替换端点，必要时插点
            for s in segs:
                x1, y1, x2, y2 = s
                n1 = shifts.get((round(x1,3), round(y1,3)))
                n2 = shifts.get((round(x2,3), round(y2,3)))
                if n1:
                    snapped += 1
                    x1, y1 = n1
                if n2:
                    snapped += 1
                    x2, y2 = n2
                if legal(x1, y1, x2, y2):
                    new_lines.append(dict(Layer=ly, X1=round(x1,3), Y1=round(y1,3),
                                          X2=round(x2,3), Y2=round(y2,3)))
                else:
                    # 插点修复
                    ins = fix_end((x1,y1), (x2,y2), None)
                    if ins is None:
                        failed_ends += 1
                        new_lines.append(dict(Layer=ly, X1=round(x1,3), Y1=round(y1,3),
                                              X2=round(x2,3), Y2=round(y2,3)))
                    else:
                        inserted += 1
                        m = ins[0]
                        new_lines.append(dict(Layer=ly, X1=round(x1,3), Y1=round(y1,3),
                                              X2=round(m[0],3), Y2=round(m[1],3)))
                        new_lines.append(dict(Layer=ly, X1=round(m[0],3), Y1=round(m[1],3),
                                              X2=round(x2,3), Y2=round(y2,3)))
        e['lines'] = new_lines
        out.append(e)

    # 统计最终端点精度
    exact = total = 0
    pset = {}
    for n, ps in pads.items():
        pset[n] = set((round(p['x'],2), round(p['y'],2)) for p in ps)
    for e in out:
        if e.get('failed'): continue
        for l in e['lines']:
            for (x,y) in ((l['X1'],l['Y1']),(l['X2'],l['Y2'])):
                total += 1
                if (round(x,2), round(y,2)) in pset.get(e['net'], set()):
                    exact += 1
    print('snapped endpoints: %d    inserted mid points: %d    unfixable: %d'
          % (snapped, inserted, failed_ends))
    print('endpoints exactly on pad center: %d / %d (%.1f%%)'
          % (exact, total, 100*exact/max(total,1)))
    illeg = sum(1 for e in out for l in e['lines']
                if not legal(l['X1'],l['Y1'],l['X2'],l['Y2']))
    print('illegal-angle segs:', illeg)
    print('total segs:', sum(len(e['lines']) for e in out))
    json.dump(out, io.open(a.out,'w',encoding='utf-8'), ensure_ascii=False)
    print('[out]', a.out)


if __name__ == '__main__':
    main()
