# -*- coding: utf-8 -*-
"""分批增量布线：把从零开始的大板拆成若干批次，逐批滚上去。

为什么需要：B09A_b5 整板 181 个网、152 个待布，一次性跑 7800 秒连 pass0 都跑不完，
路由器超时**不产出任何文件**（实测 `超时无产物`）。分批后每批 25 网、1800 秒，
上一批的产物作为下一批的 seed（其余网就是障碍），必然能在预算内产出。

usage: incremental_route.py <board> [--seed plan.json] [--batch 25] [--time 1800]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
R = ROOT + '/.work_b04r_route_20261202/scripts/router_neg18.py'
DUMP = ROOT + '/.work_route_20261205/dumps'
V2 = ROOT + '/.work_route_20261205/v2_local'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def log(s):
    print(s, flush=True)


def main():
    a = sys.argv[1:]
    board = a[0]
    batch = int(a[a.index('--batch') + 1]) if '--batch' in a else 25
    cap = int(a[a.index('--time') + 1]) if '--time' in a else 1800
    seed = a[a.index('--seed') + 1] if '--seed' in a else None
    model = os.path.join(DUMP, board + '.json')
    cur = os.path.join(V2, board + '.inc00.json')
    if seed and os.path.exists(seed):
        import shutil
        shutil.copy(seed, cur)
        log('起点：%s' % seed)
    todo = []
    if os.path.exists(cur):
        todo = [e['net'] for e in jl(cur) if e.get('failed')]
    else:
        # 没有起点：用云的失败网全集（等同全网）
        cp = os.path.join(ROOT, '.work_route_20261205', board + '_cloud.json')
        if os.path.exists(cp):
            import shutil
            shutil.copy(cp, cur)
            todo = [e['net'] for e in jl(cur) if e.get('failed')]
    if not todo:
        log('没有待布网')
        return 0
    log('%s 待布 %d 网，每批 %d，单批上限 %ds' % (board, len(todo), batch, cap))
    n = 0
    while todo:
        grp, todo = todo[:batch], todo[batch:]
        n += 1
        out = os.path.join(V2, board + '.inc%02d.json' % n)
        rep = out.replace('.json', '.rep.json')
        tp = os.path.join(V2, board + '.inc_targets.json')
        json.dump(grp, open(tp, 'w'), ensure_ascii=False)
        cmd = [sys.executable, R, '--model', model, '--out', out, '--report', rep,
               '--seed', cur, '--only', tp, '--iters', '6', '--time', str(cap),
               '--rip-max', '24']
        env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0',
                   ROUTE_ORDER='short', ROUTE_VIA_PAD_INFLATE='20')
        t0 = time.time()
        log('[批 %d] %d 网 ...' % (n, len(grp)))
        try:
            subprocess.run(cmd, capture_output=True, env=env, timeout=cap * 3 + 600)
        except subprocess.TimeoutExpired:
            log('[批 %d] 超时，保留上一批' % n)
            break
        if not os.path.exists(out):
            log('[批 %d] 无产物，保留上一批' % n)
            break
        d = jl(out)
        left = [e['net'] for e in d if e.get('failed')]
        log('[批 %d] 完成 %ds，累计待布 %d' % (n, time.time() - t0, len(left)))
        cur = out
        # 这一批没解决的网放回队尾再试一轮（最多两轮）
        todo = [x for x in todo] + (left if n <= 2 else [])
        if not todo:
            break
    d = jl(cur)
    left = [e['net'] for e in d if e.get('failed')]
    log('最终：%s 待布 %d / 总 %d' % (board, len(left), len(d)))
    import shutil
    shutil.copy(cur, os.path.join(V2, board + '.json'))
    log('已写 %s' % os.path.join(V2, board + '.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
