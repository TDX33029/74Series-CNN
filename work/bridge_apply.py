#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""电源孤岛桥接上板器（2026-12-09）。持 edalock 串行执行：
开工程 -> 开文档(API uuid) -> pcb list 就绪校验 -> CLI pcb track 逐段画桥
-> pcb save -> pour-rebuild x2/save -> 原生 DRC 复验 -> 落盘记录。
只画计划文件里列出的线段；不删任何东西（失败的段在报告里记录，不自动回滚删除新段以免误伤）。
usage: python work/bridge_apply.py B06A_CONV2_b9 B10A_ARGMAX_b2
计划来源: .work_route_20261205/bridge/<board>_plan.json
"""
import json
import os
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF          # noqa: E402  (call/jl/window/resolve/open_doc_api/snapshot/ready/drc_run/save_ok)
from edalock import eda_lock       # noqa: E402


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def apply_one(board):
    plan = json.load(open(os.path.join(ROOT, '.work_route_20261205/bridge/%s_plan.json' % board),
                          encoding='utf-8'))
    net = plan['net']
    proj, pcb = PF.resolve(board)
    win = PF.window()
    if not win:
        raise RuntimeError('无窗口')
    base = ['--doc', pcb, '--project', proj, '--window', win]
    log('%s proj=%s pcb=%s win=%s net=%s lines=%d vias=%d'
        % (board, proj[:8], pcb[:8], win[:8], net, len(plan.get('lines') or []), len(plan.get('vias') or [])))

    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('  project open rc=%d tail=%s' % (rc, (so or '')[-100:].replace('\n', ' ')))
    n = PF.ready(base, pcb, proj, win)
    if not n:
        raise RuntimeError('文档未就绪（pcb list 读不到器件）')
    log('  就绪（%d 个器件）' % n)

    # 基线 DRC（写前必须确认当前就是计划假设的未连状态；若已全通则跳过）
    d0 = PF.drc_run(base)
    if d0 is None:
        raise RuntimeError('基线 DRC 无有效输出，中止（K81）')
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or d0.get('counts') or {}
    log('  写前 DRC counts=%s passed=%s' % (c0, d0.get('passed')))
    if (d0.get('passed') is True) or (not c0):
        log('  !! 写前已全通，跳过画桥')
        return {'board': board, 'skipped': 'already-clear', 'before': c0}

    rec = {'board': board, 'net': net, 'written': [], 'failed': [], 'before_counts': c0}
    for ln in plan.get('lines') or []:
        rc, so = PF.call(['pcb', 'track', '--x1', '%.2f' % ln['x1'], '--y1', '%.2f' % ln['y1'],
                          '--x2', '%.2f' % ln['x2'], '--y2', '%.2f' % ln['y2'],
                          '--layer', str(ln['layer']), '--net', ln.get('net') or net,
                          '--width', str(ln.get('width', 6))] + base, 600)
        if rc == 0:
            rec['written'].append(ln)
            log('  track OK %s L%s (%s,%s)->(%s,%s)' % (ln.get('net') or net, ln['layer'], ln['x1'], ln['y1'], ln['x2'], ln['y2']))
        else:
            rec['failed'].append({'line': ln, 'tail': (so or '')[-200:]})
            log('  track 失败 L%s (%s,%s)->(%s,%s): %s'
                % (ln['layer'], ln['x1'], ln['y1'], ln['x2'], ln['y2'], (so or '')[-160:].replace('\n', ' ')))
    for v in plan.get('vias') or []:
        vx, vy = (v[0], v[1]) if not isinstance(v, dict) else (v['x'], v['y'])
        rc, so = PF.call(['pcb', 'via', '--x', '%.2f' % vx, '--y', '%.2f' % vy,
                          '--net', (v.get('net') if isinstance(v, dict) else None) or net,
                          '--diameter', str(PF.VIA_D), '--hole', str(PF.VIA_H)] + base, 600)
        if rc == 0:
            rec['written'].append({'via': v})
            log('  via OK (%s,%s)' % (vx, vy))
        else:
            rec['failed'].append({'via': v, 'tail': (so or '')[-200:]})
            log('  via 失败 (%s,%s): %s' % (vx, vy, (so or '')[-160:].replace('\n', ' ')))

    if rec['failed']:
        rec['error'] = '有 %d 个对象没写进去，中止后续 pour/DRC 判定' % len(rec['failed'])
        return rec

    if not PF.save_ok(base):
        rec['error'] = 'save 失败'
        return rec
    log('  save OK，pour-rebuild x2…')
    for i in range(2):
        rc, so = PF.call(['pcb', 'pour-rebuild'] + base, 2400)
        log('  pour-rebuild#%d rc=%d' % (i + 1, rc))
        if not PF.save_ok(base):
            rec['error'] = 'pour 后 save 失败（第 %d 轮）' % (i + 1)
            return rec

    d1 = PF.drc_run(base)
    if d1 is None:
        rec['error'] = '写后 DRC 无有效输出'
        return rec
    res = d1.get('result') if isinstance(d1, dict) else None
    counts = (res.get('counts') if isinstance(res, dict) else None) or d1.get('counts') or {}
    rec['after_counts'] = counts
    rec['after_passed'] = d1.get('passed')
    rec['conn_nets'] = PF.conn_nets(d1)
    log('  == %s 写后 DRC counts=%s passed=%s conn_nets=%s'
        % (board, counts, d1.get('passed'), rec['conn_nets']))
    return rec


def main():
    boards = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not boards:
        print('usage: python work/bridge_apply.py <board> [<board>...]')
        return 2
    results = []
    with eda_lock(timeout=7200, tag='bridge_apply'):
        for b in boards:
            try:
                r = apply_one(b)
            except Exception as e:
                r = {'board': b, 'error': 'EXC %s' % e}
                log('%s 异常: %s' % (b, e))
            results.append(r)
            out = os.path.join(ROOT, '.work_route_20261205/bridge/%s_apply.json' % b)
            json.dump(r, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            log('  记录 -> %s' % out)
    for r in results:
        ok = (r.get('after_passed') is True) or ('after_counts' in r and not r['after_counts'])
        print('%s : %s %s' % (r.get('board'), 'PASS' if ok else 'CHECK', r.get('error') or r.get('after_counts') or r.get('skipped') or ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
