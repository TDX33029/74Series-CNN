# -*- coding: utf-8 -*-
"""第三轮返修（残网清零）：VPI=20 + 更大预算/rip

原说明：VPI=20 本地批量返修：对 37 块板用 VPI=20 只重布失败网，产出 v3_local 并离线复算。

- seed = cloud_out / out 中 failed 最少的计划
- VPI=20（真实下限 17.99，连接器焊盘 50mil 缝）解锁「焊盘旁换层」
- 无 plan 的 B09A_b4/b5 走全量布线
- 每块硬超时，结果落 results.json，可续跑（已有产物则跳过）
"""
import json, os, subprocess, sys, time, threading
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
R    = ROOT + '/.work_b04r_route_20261202/scripts/router_neg18.py'
V    = ROOT + '/.work_b04r_route_20261202/scripts/verify_plan.py'
if not os.path.exists(V):
    for p in ('/.work_b04r_route_20261202/scripts/verify_plan.py',):
        if os.path.exists(ROOT + p): V = ROOT + p
CAND = (ROOT + '/.work_route_20261205/cloud_out', ROOT + '/.work_route_20261205/out')
DUMP = ROOT + '/.work_route_20261205/dumps'
OUTD = ROOT + '/.work_route_20261205/v3_local'
TMP  = os.path.join(os.environ.get('TEMP', '/tmp'), 'v2r')
RES  = OUTD + '/results.json'
os.makedirs(OUTD, exist_ok=True); os.makedirs(TMP, exist_ok=True)
LOCK = threading.Lock()
MAXW = int(os.environ.get('MAXW', '6'))

def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]

def load_res():
    if os.path.exists(RES):
        try: return json.load(open(RES, encoding='utf-8'))
        except Exception: pass
    return {}

def save_res(d):
    # 合并写：多 worker 并发时各自 save 整份字典会互相覆盖（实测丢过结论）。
    with LOCK:
        cur = {}
        if os.path.exists(RES):
            try: cur = json.load(open(RES, encoding='utf-8'))
            except Exception: cur = {}
        cur.update(d)
        tmp = RES + '.tmp'
        json.dump(cur, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        os.replace(tmp, RES)

def best(b):
    c = []
    for base in CAND:
        p = os.path.join(base, b, 'plan_final.json')
        if os.path.exists(p):
            try: c.append((sum(1 for e in jl(p) if e.get('failed')), p))
            except Exception: pass
    return sorted(c)[0] if c else (None, None)

def verify(board, plan):
    if not os.path.exists(V): return None
    rp = os.path.join(TMP, 'v_%s.json' % board)
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    try:
        subprocess.run([sys.executable, V, '--dump', os.path.join(DUMP, board + '.json'),
                        '--plan', plan, '--out', rp],
                       capture_output=True, env=env, timeout=1800)
        if os.path.exists(rp):
            d = jl(rp)
            return len(d.get('errors') or [])
    except Exception:
        pass
    return None

def work(board):
    res = load_res()
    if board in res and res[board].get('state') in ('done', 'verified'): return
    # 产物已在盘上（上一轮算完但结论被竞态覆盖）：只复算，不重布
    op0 = os.path.join(OUTD, board + '.json')
    if os.path.exists(op0) and os.path.getsize(op0) > 1000:
        n0b, _ = best(board)
        try:
            after0 = sum(1 for e in jl(op0) if e.get('failed'))
        except Exception:
            after0 = None
        if after0 is not None:
            err0 = verify(board, op0)
            save_res({board: dict(state='verified', before=n0b, after=after0,
                                  errors=err0, sec=0, plan=op0,
                                  note='已有产物，复算补录')})
            print('%-22s %5s -> %-5s err=%-5s (补录)' % (board, n0b, after0, err0), flush=True)
            return
    n0, seed = best(board)
    if seed and n0 == 0:
        res[board] = dict(state='done', before=0, after=0, errors=0, sec=0,
                          plan=seed, note='原计划已全布通')
        save_res(res); return
    fails = [e['net'] for e in jl(seed) if e.get('failed')] if seed else None
    full = fails is None
    budget = 3600 if (full or (n0 or 0) > 10) else (1800 if (n0 or 0) > 3 else 900)
    op = os.path.join(OUTD, board + '.json'); rp = os.path.join(OUTD, board + '.rep.json')
    for f in (op, rp):
        if os.path.exists(f): os.remove(f)
    a = [sys.executable, R, '--model', os.path.join(DUMP, board + '.json'),
         '--out', op, '--report', rp, '--iters', '8', '--time', str(budget),
         '--rip-max', '48']
    tp = None
    if full:
        a += ['--w', '2.0']
    else:
        tp = os.path.join(TMP, 'f_%s.json' % board)
        json.dump(fails, open(tp, 'w'), ensure_ascii=False)
        a += ['--seed', seed, '--only', tp]
    env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short',
               ROUTE_VIA_PAD_INFLATE='20')
    t0 = time.time()
    try:
        subprocess.run(a, capture_output=True, env=env, timeout=budget * 3 + 600)
    except subprocess.TimeoutExpired:
        res[board] = dict(state='timeout', before=n0, after=None, sec=int(time.time()-t0),
                          plan=None, note='超时无产物')
        save_res(res); return
    sec = int(time.time() - t0)
    if not os.path.exists(op):
        res[board] = dict(state='noprod', before=n0, after=None, sec=sec, plan=None,
                          note='无产物')
        save_res(res); return
    after = sum(1 for e in jl(op) if e.get('failed'))
    err = verify(board, op)
    res[board] = dict(state='verified', before=n0, after=after, errors=err, sec=sec,
                      plan=op, note='VPI20 返修')
    save_res(res)
    print('%-22s %5s -> %-5s err=%-5s %4ds' % (board, n0, after, err, sec), flush=True)

def main(boards):
    with ThreadPoolExecutor(max_workers=MAXW) as ex:
        list(ex.map(work, boards))

if __name__ == '__main__':
    bs = sys.argv[1:]
    if not bs:
        w = json.load(open(ROOT + '/.work_route_20261205/worklist.json', encoding='utf-8'))
        bs = [(b.get('board') or b.get('name')) for b in w]
        bs = [b for b in bs if b not in ('B09A_FC2_b4', 'B09A_FC2_b5')]
        bs += ['B09A_FC2_b4', 'B09A_FC2_b5']
    print('待处理 %d 块，并发 %d' % (len(bs), MAXW), flush=True)
    main(bs)
    print('ALL_DONE', flush=True)
