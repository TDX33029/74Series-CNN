# -*- coding: utf-8 -*-
"""计划归一化：合并同层共线重叠线段、去掉完全重复段。

## 为什么必须做（2026-12-07）

`pcb plan-apply` 写完会做长度核对：`expectedMil`（计划）vs `actualMil`（板上）。
路由器给的计划里存在**共线重叠段**（CLK 在 L2 上 `(2552,1788)-(2164,1788)`
与 `(2616,1788)-(2164,1788)` 重叠 388 mil），EDA 合并后实际铜更短，
核对失败 ⇒ `ok:false` ⇒ 整块落进「逐网重试」，每块板多花 30~60 分钟。

合并共线重叠段**不改变铜的几何**（区间并集相同），只让 plan-apply 的核对通过。

usage: normalize_plan.py <board> [...] [--dry]
"""
import json
import os
import sys

OUT = 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/out'


def norm_net(entry):
    by = {}      # (layer, 'H', y) -> [(a,b)]
    vert = {}
    diag = []
    seen = set()
    for ln in entry.get('lines') or []:
        L = ln['Layer']
        x1, y1, x2, y2 = (round(float(ln['X1']), 3), round(float(ln['Y1']), 3),
                          round(float(ln['X2']), 3), round(float(ln['Y2']), 3))
        if abs(y1 - y2) < 1e-6:
            k = (L, 'H', y1)
            by.setdefault(k, []).append((min(x1, x2), max(x1, x2)))
        elif abs(x1 - x2) < 1e-6:
            k = (L, 'V', x1)
            vert.setdefault(k, []).append((min(y1, y2), max(y1, y2)))
        else:
            key = (L, x1, y1, x2, y2)
            key2 = (L, x2, y2, x1, y1)
            if key in seen or key2 in seen:
                continue
            seen.add(key)
            diag.append(ln)
    out = []
    for (L, kind, c), ivs in list(by.items()) + list(vert.items()):
        ivs.sort()
        merged = []
        for (a, b) in ivs:
            if merged and a <= merged[-1][1] + 1e-6:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for (a, b) in merged:
            if b - a < 1e-6:
                continue
            if kind == 'H':
                out.append({'Layer': L, 'X1': a, 'Y1': c, 'X2': b, 'Y2': c})
            else:
                out.append({'Layer': L, 'X1': c, 'Y1': a, 'X2': c, 'Y2': b})
    out += diag
    return out


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    boards = [x for x in a if not x.startswith('--')]
    for b in boards:
        p = os.path.join(OUT, b, 'plan_final.json')
        plan = json.load(open(p, encoding='utf-8'))
        n0 = sum(len(e.get('lines') or []) for e in plan)
        for e in plan:
            if e.get('failed'):
                continue
            e['lines'] = norm_net(e)
        n1 = sum(len(e.get('lines') or []) for e in plan)
        print('%-18s lines %d -> %d' % (b, n0, n1))
        if not dry and n1 != n0:
            import shutil
            shutil.copy(p, p + '.bak_norm')
            json.dump(plan, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
