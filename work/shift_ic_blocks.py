#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 IC 块整体上移（K142，用户 2026-12-06 裁决）。

## 背景

K65/K142：**90~100% 的失败网都连到板底边连接器**，而底边连接器带
（y 0..431）与第一排 IC（y=444 起）之间只剩 **13 mil** 逃逸缝。
布线算法再怎么调也没用，必须动布局。

## 只动正面 IC，不动 LED、不动背面件

| 类别 | kind | 是否上移 | 原因 |
|---|---|---|---|
| IC | `IC` | ✅ | 就是它们挡住了逃逸缝 |
| LED | `LED` | ❌ | C2：最右侧固定列、`rot=0`、122 mil 节距 |
| 背面驱动件 | `Rled`/`Rbase`/`Q` | ❌ | **C2：必须与 LED 同 y** |
| 连接器 | `conns` | ❌ | B3：位置由叠板咬合决定 |

## 每块板的位移量（自适应）

`shift = min(MAX_SHIFT, top_remain - MARGIN)`

* `top_remain` = 顶部连接器带下缘(2797.766) − 本板 IC 上缘
* `MARGIN = 20` mil（留安全余量）
* 若算出的 shift <= 0，该板不动（并记 FAIL 报出来）

## usage

```
shift_ic_blocks.py [--max-shift 300] [--margin 20] [--boards a,b] [--apply] [--dry]
```

默认 dry-run，只打印每块板的位移量与预期余量。
`--apply` 才会写回 `pcb_bN.json`（留 `.bak_shift_<ts>` 备份）。
"""
import argparse
import glob
import json
import os
import shutil
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
AUTH = os.path.join(ROOT, 'tools/split_rebuild_20261126/.work/auth')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')

CONN_TOP_Y0 = 2797.766        # 顶部连接器带下缘（K27 实测 bbox）
IC_KINDS = {'IC'}             # 只动这一类
# 明确不动（LED 与背面驱动件由 C2 锁定；conns 单独存，不在 parts 里）
FIXED_KINDS = {'LED', 'Rled', 'Rbase', 'Q', 'R', 'conn'}


def log(s):
    print(s, flush=True)


def is_conn_ref(ref):
    r = ref[1:] if ref.startswith('J') else ''
    return ref.startswith('J') and r.isdigit()


def ic_top_from_parts(parts):
    top = None
    for p in parts:
        if p.get('layer') != 1:
            continue
        if p.get('kind') not in IC_KINDS:
            continue
        if is_conn_ref(p.get('ref') or ''):
            continue
        y, h = float(p.get('y') or 0), float(p.get('h') or 0)
        hi = y + h / 2.0
        top = hi if top is None else max(top, hi)
    return top


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-shift', type=float, default=300)
    ap.add_argument('--margin', type=float, default=20)
    ap.add_argument('--boards', default='')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(AUTH, '*_pcb_b*.json')))
    files = [f for f in files if '.bak' not in os.path.basename(f)]
    if a.boards:
        want = [x.strip() for x in a.boards.split(',') if x.strip()]
        files = [f for f in files
                 if os.path.basename(f).replace('_pcb_b', '_b').replace('.json', '')
                 in want
                 or any(w in os.path.basename(f) for w in want)]
    log('扫描 %d 个布局文件（max_shift=%.0f, margin=%.0f）'
        % (len(files), a.max_shift, a.margin))
    log('%-24s %6s %9s %9s %9s %s'
        % ('布局文件', 'IC件', 'IC上缘', '顶部余量', '本次位移', '判定'))
    log('-' * 84)

    done = skip = bad = 0
    rows = []
    for f in files:
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception as ex:
            log('%-24s !! 读取失败 %s' % (os.path.basename(f), ex))
            bad += 1
            continue
        parts = d.get('parts') or []
        ics = [p for p in parts
               if p.get('layer') == 1 and p.get('kind') in IC_KINDS
               and not is_conn_ref(p.get('ref') or '')]
        top = ic_top_from_parts(parts)
        if top is None:
            log('%-24s %6d %9s %9s %9s %s'
                % (os.path.basename(f), len(ics), '-', '-', '-', '无 IC，跳过'))
            skip += 1
            continue
        remain = CONN_TOP_Y0 - top
        shift = min(a.max_shift, remain - a.margin)
        if shift <= 0:
            log('%-24s %6d %9.1f %9.1f %9.1f %s'
                % (os.path.basename(f), len(ics), top, remain, 0.0, '❌ 无空间，不动'))
            bad += 1
            rows.append(dict(file=os.path.basename(f), n_ic=len(ics), top=top,
                             remain=remain, shift=0.0, ok=False))
            continue
        rows.append(dict(file=os.path.basename(f), n_ic=len(ics), top=top,
                         remain=remain, shift=round(shift, 3), ok=True))
        log('%-24s %6d %9.1f %9.1f %9.1f %s'
            % (os.path.basename(f), len(ics), top, remain, shift, 'OK'))
        if a.apply:
            bak = f + '.bak_shift_%s' % time.strftime('%Y%m%d_%H%M%S')
            shutil.copy2(f, bak)
            for p in ics:
                p['y'] = round(float(p.get('y') or 0) + shift, 3)
            json.dump(d, open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            done += 1
        else:
            done += 1
    log('-' * 84)
    log('%s：可移 %d 块，无空间 %d 块，无 IC %d 块'
        % ('已应用' if a.apply else 'dry-run', done, bad, skip))
    outp = os.path.join(ROOT, '.work_route_20261205/shift_plan.json')
    json.dump(rows, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('明细: %s' % outp)
    if bad:
        log('❌ 无空间的布局（需人工裁决）：')
        for r in rows:
            if not r['ok']:
                log('   %-26s 余量 %.1f mil' % (r['file'], r['remain']))


if __name__ == '__main__':
    main()
