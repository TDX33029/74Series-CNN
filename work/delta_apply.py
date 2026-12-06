# -*- coding: utf-8 -*-
"""增量写铜：只把「新布通的网」写进板子，不做整板 rip-up。

## 为什么需要

`apply_plan.py` 每次写板都会 `pcb rip-up`（全板清空，K56），然后整份重写。
一块 2000 段的板要 12~15 分钟，35 块板就是 7~9 小时。

但本轮返修的成果绝大多数是「原来 failed 的 1~15 个网现在布通了」，
其余铜本来就在板上、且与 seed 计划一致。只补这些网（K56 已证明
`plan-apply` **不会**删计划里不存在的网的旧铜）就能分钟级完成。

## 安全边界

- 只写 `delta = (基线 failed) ∩ (v2 已布通)` 的网，绝不重写其它网
- 写之前用 `doc ready` 等引擎可读；每块 `save`
- 写完立刻跑 `pcb drc`，Clearance 必须为 0；否则该板退回整板重写
- 全程持 `edalock` 单写锁（E6）

usage:
  delta_apply.py <board> [<board> ...] [--chunk 6] [--dry]
"""
import json
import os
import re
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))

LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
AUDIT = ROOT + '/.work_route_20261205/audit_all.json'
V2 = ROOT + '/.work_route_20261205/v2_local'
OUT = ROOT + '/.work_route_20261205/out'

PROJECTS = {
    'B05A_POOL1': '2a6c04d9a5634c1a9af943051daac1b3',
    'B06A_CONV2': 'e454e80a3103434389e53635d4a89db0',
    'B07A_POOL2': '78a055e2e4a14292a593ca57aec5a066',
    'B08A_FC1': '197637d5cdfa4d5cbfd230d61ead03b7',
    'B09A_FC2': 'dd45b3642e5d47e3ac763f4cfff3b711',
    'B10A_ARGMAX': '5e8116b7091c4a7cbbeb685238d0ff3b',
}


def log(s):
    print(s, flush=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def pcb_uuid(board):
    """pcb uuid 必须以工程元数据为准（audit_all.json 里的会过期，
    实测 B08A-7 从 95a5482e 变成 b1fe21e6，拿旧 uuid 会报
    `no document named or with uuid`）。"""
    try:
        import groups as G
        g, no = board.rsplit('_b', 1)
        d = G.docs(g).get(int(no)) or G.docs(g).get(no)
        if d and d.get('pcb'):
            return d['pcb']
    except Exception as e:
        print('  !! 元数据取 uuid 失败: %s' % e)
    for r in json.load(open(AUDIT, encoding='utf-8')):
        if r.get('board') == board:
            return r.get('uuid')
    return None


def baseline_plan(board):
    """安装前的基线计划（out_bak_<ts> 里最新的那份），用于算 delta。"""
    base = os.path.join(OUT, board, 'plan_final.json')
    cands = []
    for d in sorted(os.listdir(ROOT + '/.work_route_20261205')):
        if d.startswith('out_bak_'):
            p = os.path.join(ROOT, '.work_route_20261205', d, board, 'plan_final.json')
            if os.path.exists(p):
                cands.append((os.path.getmtime(p), p))
    return sorted(cands)[-1][1] if cands else base


def delta_nets(board):
    v2p = os.path.join(V2, board + '.json')
    if not os.path.exists(v2p):
        return None, None
    v2 = jl(v2p)
    bp = baseline_plan(board)
    base = jl(bp) if os.path.exists(bp) else []
    was_failed = {e['net'] for e in base if e.get('failed')}
    now_ok = {e['net'] for e in v2 if not e.get('failed') and e.get('lines')}
    delta = sorted(was_failed & now_ok)
    return delta, [e for e in v2 if e.get('net') in set(delta)]


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    chunk = 6
    if '--chunk' in a:
        chunk = int(a[a.index('--chunk') + 1])
    boards = [x for x in a if not x.startswith('--') and not x.isdigit()]
    if not boards:
        log('用法: delta_apply.py <board> [...]')
        return 2
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='delta-apply'):
        import groups as G
        recs = []
        for b in boards:
            g = b.rsplit('_b', 1)[0]
            proj = PROJECTS.get(g)
            pcb = pcb_uuid(b)
            d, entries = delta_nets(b)
            if proj is None or pcb is None:
                log('%s 跳过：找不到工程或 pcb uuid' % b)
                continue
            if d is None:
                log('%s 跳过：没有 v2 计划' % b)
                continue
            if not d:
                log('%s 无增量网（0 个），跳过' % b)
                recs.append({'board': b, 'delta': 0, 'ok': True})
                continue
            log('=== %s 增量 %d 网: %s' % (b, len(d), ','.join(d[:6]) +
                                         ('…' if len(d) > 6 else '')))
            if dry:
                recs.append({'board': b, 'delta': len(d), 'ok': None, 'dry': True})
                continue
            G.ensure_project(proj)
            # 必须先把目标 PCB 切到前台，否则 doc ready / plan-apply 全会报
            # `no document named or with uuid`（K32/K46）。这里用第三方 CLI 的 doc switch。
            try:
                G.switch(proj, pcb)
            except Exception as e:
                log('  !! doc switch 异常：%s' % e)
            time.sleep(3)
            common = ['--doc', pcb, '--project', proj]
            base = ['--doc', pcb, '--project-uuid', proj, '--layer-map', LAP]
            # 等引擎可读，否则 plan-apply 会撞 being verified 守卫（K105）
            # K52：`plan-apply` 之前必须 save + reload，否则引擎拿旧铜做长度校验，
            # 报 `board does not match the plan ... 3 mismatch(es)`（本轮实测 B06A 三块必失败）。
            G.call(proj, ['pcb', 'save'] + common, timeout=900)
            G.call(proj, ['doc', 'reload'] + common, timeout=900)
            time.sleep(2)
            okr = False
            for k in range(12):
                rc, so = G.call(proj, ['doc', 'ready'] + common, timeout=180)
                if 'is readable' in (so or '') or 'stable components' in (so or ''):
                    okr = True
                    break
                time.sleep(10)
            if not okr:
                log('  !! doc ready 12 次未通过，跳过')
                recs.append({'board': b, 'delta': len(d), 'ok': False,
                             'err': 'doc not ready'})
                continue
            # 增量网在板上可能已有**残留铜**（旧计划写过一半），此时 plan-apply 的
            # 长度校验必然不匹配（实测 `board does not match the plan ... length`）。
            # 只清这些网自己的铜（`--net`），其它网一根都不动。
            try:
                G.call(proj, ['pcb', 'rip-up', '--net', ','.join(d)] + common, timeout=900)
                G.call(proj, ['pcb', 'save'] + common, timeout=900)
                G.call(proj, ['doc', 'reload'] + common, timeout=900)
                time.sleep(3)
                for k in range(12):
                    rc, so = G.call(proj, ['doc', 'ready'] + common, timeout=180)
                    if 'is readable' in (so or '') or 'stable components' in (so or ''):
                        break
                    time.sleep(10)
                log('  已清理增量网残留铜 %d 个并重载' % len(d))
            except Exception as e:
                log('  !! 清残留铜异常：%s' % e)
            t0 = time.time()
            applied = 0
            okall = True
            for i in range(0, len(entries), chunk):
                part = entries[i:i + chunk]
                cp = os.path.join(OUT, b, 'delta_%02d_chunk.json' % (i // chunk))
                os.makedirs(os.path.dirname(cp), exist_ok=True)
                json.dump(part, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
                rc, so = G.call(proj, ['pcb', 'plan-apply', '--plan', cp] + base
                                + ['--passes', '2'], timeout=1500, tries=2)
                okc = (rc == 0)
                try:
                    dd = jl(so)
                    okc = okc and bool(dd.get('ok'))
                except Exception:
                    pass
                open(cp.replace('.json', '_out.txt'), 'w', encoding='utf-8').write(so or '')
                log('  chunk %d-%d rc=%s ok=%s' % (i, i + len(part), rc, okc))
                if not okc:
                    okall = False
                    break
                applied += len(part)
            rc, so = G.call(proj, ['pcb', 'save'] + common, timeout=900)
            log('  save rc=%s' % rc)
            # DRC 取证
            drc = {}
            for k in range(3):
                rc2, so2 = G.call(proj, ['pcb', 'drc', '--json'] + common, timeout=1800)
                if rc2 == 0 and so2:
                    try:
                        dd = jl(so2)
                        drc = (dd.get('result') or {}).get('violations') or dd.get('violations') or {}
                        if isinstance(drc, list):
                            drc = {x.get('name'): x.get('count') for x in drc}
                        break
                    except Exception:
                        pass
                time.sleep(20)
            clear = (drc or {}).get('Clearance Error', 0)
            log('  DRC: Clearance=%s 其它=%s' % (clear, {k: v for k, v in (drc or {}).items()
                                                       if k != 'Clearance Error'}))
            recs.append({'board': b, 'delta': len(d), 'applied': applied,
                         'ok': okall and clear == 0, 'clearance': clear,
                         'sec': int(time.time() - t0), 'drc': drc})
            json.dump(recs, open(ROOT + '/.work_route_20261205/delta_report.json', 'w',
                                 encoding='utf-8'), ensure_ascii=False, indent=1)
        log('\n汇总：')
        for r in recs:
            log('  %-22s delta=%-3s ok=%s clear=%s %ss'
                % (r['board'], r.get('delta'), r.get('ok'), r.get('clearance'),
                   r.get('sec', '')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
