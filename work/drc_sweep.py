# -*- coding: utf-8 -*-
"""全批独立 DRC 复验（E5：主控自己读，不采信任何自报数字）。

判据（K81/K93/K109）：
  * rc == 0 且 DRC 输出非空（空 == 根本没跑成，不能当 0）
  * Clearance Error == 0
  * 非电源未连信号网集合 == 计划 failed 集合（多出来的才算问题）

usage: drc_sweep.py [--only a,b] [--groups B06A]
"""
import json
import os
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G  # noqa: E402

OUT = os.path.join(ROOT, '.work_route_20261205/out')
RES = os.path.join(ROOT, '.work_route_20261205/drc_sweep.json')
POWER = {'GND', '+5V', '+VLED', ''}


def jl(t):
    i = t.find('{')
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def walk_errors(d):
    """返回 (counts, 未连信号网集合)"""
    import collections
    c = collections.Counter()
    nets = set()

    def walk(n):
        if isinstance(n, dict):
            et = n.get('errorType')
            if isinstance(et, str):
                c[et] += 1
                if et == 'Connection Error':
                    ex = (n.get('explanation') or {}).get('errData') or {}
                    nm = (ex.get('net') or '').strip()
                    if nm and nm not in POWER:
                        nets.add(nm)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result') or d)
    if d.get('counts'):
        c = collections.Counter({k: int(v) for k, v in d['counts'].items()})
        for v in d.get('violations') or []:
            if v.get('rule') == 'Connection Error':
                nm = (v.get('net') or '').strip()
                if nm and nm not in POWER:
                    nets.add(nm)
    return dict(c), nets


def main():
    a = sys.argv[1:]
    only = set()
    if '--only' in a:
        only = {x for x in a[a.index('--only') + 1].split(',') if x}
    groups = ''
    if '--groups' in a:
        groups = a[a.index('--groups') + 1]
    res = {}
    if os.path.exists(RES):
        try:
            res = json.load(open(RES, encoding='utf-8'))
        except Exception:
            res = {}
    boards = []
    for b in sorted(os.listdir(OUT)):
        if only and b not in only:
            continue
        if groups and not b.startswith(groups):
            continue
        if not os.path.exists(os.path.join(OUT, b, 'plan_final.json')):
            continue
        boards.append(b)
    print('待复核 %d 块' % len(boards), flush=True)
    for b in boards:
        if b in res and res[b].get('status') == 'PASS':
            continue
        if '_b' in b:
            g, no = b.rsplit('_b', 1)
            proj = G.proj_of(g)
            pcb = G.docs(g)[int(no)]['pcb']
        else:
            # B01/B03-x/B04R_CONV1-x 这类命名不带 _b，从 q4_resume 取映射
            meta = json.load(open(os.path.join(ROOT, '.work_route_20261205/q4_resume.json'),
                                  encoding='utf-8'))
            ent = (meta.get('signal_rework') or {}).get(b) or {}
            proj, pcb = ent.get('proj'), ent.get('pcb')
            if not proj or not pcb:
                print('%-20s SKIP 无映射' % b, flush=True)
                continue
        sp = os.path.join(OUT, b, 'route_summary.json')
        plan_failed = set()
        if os.path.exists(sp):
            try:
                plan_failed = set(json.load(open(sp, encoding='utf-8')).get('failed_nets') or [])
            except Exception:
                pass
        try:
            G.ensure_project(proj)
        except Exception:
            pass
        t0 = time.time()
        rc, so = G.call(proj, ['pcb', 'drc', '--json', '--doc', pcb, '--project', proj],
                        timeout=2400)
        d = jl(so or '')
        # 注意：DRC 有违规时 CLI 也返回 rc=1，但那**不是没跑成**（K81）。
        # 判据是「有没有 JSON」，不是 rc。
        if not d:
            res[b] = {'status': 'NO_DRC', 'rc': rc, 'sec': int(time.time() - t0),
                      'tail': (so or '')[-200:]}
            print('%-20s NO_DRC rc=%s %ds %s' % (b, rc, time.time() - t0,
                                                (so or '')[-80:]), flush=True)
            json.dump(res, open(RES, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            continue
        c, nets = walk_errors(d)
        clr = c.get('Clearance Error', 0)
        unexpected = sorted(nets - plan_failed)
        ok = (clr == 0 and not unexpected)
        res[b] = {'status': 'PASS' if ok else 'FAIL', 'counts': c,
                  'clearance': clr, 'unconnected_sig': sorted(nets),
                  'plan_failed': sorted(plan_failed),
                  'unexpected': unexpected, 'sec': int(time.time() - t0)}
        print('%-20s %-5s clear=%-3s 未连信号=%-3d 计划failed=%-3d 多出=%s %ds'
              % (b, res[b]['status'], clr, len(nets), len(plan_failed),
                 unexpected[:3], time.time() - t0), flush=True)
        json.dump(res, open(RES, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(res, open(RES, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    npass = sum(1 for v in res.values() if v.get('status') == 'PASS')
    print('\nPASS %d / %d' % (npass, len(res)), flush=True)


if __name__ == '__main__':
    # E6：碰 EDA 必须持单写锁（本脚本原来漏了，靠调用方记得是错的）
    with G.lock('drc-sweep', timeout=14400):
        main()
