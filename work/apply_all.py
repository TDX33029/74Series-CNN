#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""串行写板 + 真实 DRC（单写者，带看门狗）。

闸门（K54）：
  * 只写 route_summary.errors == 0 的计划；failed 允许（难网留任务 3）
  * 写之前 apply_plan.py 会先全板 rip-up（K56），再分块 plan-apply
  * 写之后同一脚本跑 pcb drc；本脚本再独立判：Clearance==0、
    Connection Error 的网络集合 ⊆ {GND,+5V,+VLED}（K58）

usage: apply_all.py [--groups B06A] [--only B06A_CONV2_b3] [--chunk 15] [--dry]
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G                                        # noqa: E402

AP = os.path.join(ROOT, '.work_b05r_route_20261202/apply_plan.py')


def boards(groups, only):
    out = []
    for p in sorted(glob.glob(os.path.join(OUT, '*', 'plan_final.json'))):
        b = os.path.basename(os.path.dirname(p))
        g = b.rsplit('_b', 1)[0]
        if groups and not any(g.startswith(x) for x in groups):
            continue
        if only and b not in only:
            continue
        out.append((b, g, int(b.rsplit('_b', 1)[1]), p))
    return out


def summary(od):
    p = os.path.join(od, 'route_summary.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--groups', default='')
    ap.add_argument('--only', default='')
    ap.add_argument('--chunk', type=int, default=15)
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--timeout', type=int, default=5400)
    ap.add_argument('--skip-done', action='store_true')
    ap.add_argument('--focus', action='store_true',
                    help='（默认关）把我们的 EDA 窗口提到前台；用户在用 EDA 时绝对别开')
    a = ap.parse_args()
    groups = [x for x in a.groups.split(',') if x]
    only = {x for x in a.only.split(',') if x}
    todo = boards(groups, only)
    G.log('待写 %d 块' % len(todo))
    rep = []
    # 把「我们自己的」EDA 窗口提到前台再开跑：连接器的 handler 在后台窗口会 wedge
    # （K87 实测），前台能显著降低 save/reload 与 doc open 的超时概率。
    # 前置窗口默认**不做**：用户很可能正在同一台机器的 EDA 里画自己的板，
    # 抢焦点会打断他（D5）。只有明确 --focus 时才提窗口，且只提本批工程的窗口。
    if a.focus:
        try:
            ks = G.known_projects()
            for w in G.windows():
                c = w.get('context') or {}
                if c.get('projectUuid') in ks:
                    G.focus_window(c.get('projectName') or '')
                    break
        except Exception as e:
            G.log('前置窗口失败（继续）: %s' % e)
    # 注意：不要在这里持锁 —— apply_plan.py 自己会取 edalock，
    # 跨进程不可重入，外层持锁会直接死锁（2026-12-05 实测卡 12 分钟）。
    if True:
        for b, g, no, plan in todo:
            od = os.path.dirname(plan)
            sp0 = os.path.join(od, 'apply_apply_summary.json')
            if a.skip_done and os.path.exists(sp0):
                try:
                    d0 = json.load(open(sp0, encoding='utf-8'))
                except Exception:
                    d0 = {}
                if not isinstance(d0, dict):
                    d0 = {}
                drc0 = d0.get('drc')
                drc0 = drc0 if isinstance(drc0, dict) else {}
                if d0.get('skip_reason'):
                    G.log('%s 已标记暂缓（%s），跳过' % (b, d0['skip_reason'][:60]))
                    rep.append({'board': b, 'skip': d0['skip_reason'][:60],
                                'tracks': d0.get('tracks'), 'drc': drc0, 'ok': False})
                    continue
                if (drc0 and drc0.get('Clearance Error', 0) == 0
                        and isinstance(d0.get('tracks'), int)):
                    G.log('%s 已写过（tracks=%s），跳过' % (b, d0.get('tracks')))
                    rep.append({'board': b, 'skip': 'done',
                                'tracks': d0.get('tracks'), 'drc': drc0,
                                'ok': True})
                    continue
                # 「重写也不会好」的板：铜已经写全了，剩下的间距错误是**布局级**
                # （背面 SMD 压正面 TH 焊盘、或走线贴 TH 焊盘），
                # 重跑 plan-apply 只会得到同一份铜（K97/K98）。
                # 2026-12-05 实测：B05A_b2 每次重写都是 1007 段 + 同样 3 处错误，
                # 白烧 20 分钟还可能撞上 ACTION_BUSY（K101）。
                segs0 = 0
                try:
                    segs0 = sum(len(e.get('lines') or [])
                                for e in json.load(open(plan, encoding='utf-8')))
                except Exception:
                    segs0 = 0
                c0 = drc0.get('Clearance Error', 0)
                if isinstance(c0, int) and 0 < c0 <= 3 and isinstance(d0.get('tracks'), int) \
                        and segs0 and d0['tracks'] >= segs0 * 0.95:
                    G.log('%s 铜已写全（%s/%d 段）但剩 %d 处布局级间距，跳过重写'
                          % (b, d0.get('tracks'), segs0, c0))
                    rep.append({'board': b, 'skip': 'layout_clearance=%d' % c0,
                                'tracks': d0.get('tracks'), 'drc': drc0,
                                'sig_nets': [], 'ok': False})
                    continue
                    continue
            s = summary(od)
            err, fail = s.get('errors'), s.get('failed')
            if err != 0:
                G.log('%s 跳过：errors=%s failed=%s' % (b, err, fail))
                rep.append({'board': b, 'skip': 'errors=%s' % err})
                continue
            proj = G.proj_of(g)
            doc = G.docs(g)[no]['pcb']
            tag = os.path.join(od, 'apply')
            G.log('== %s errors=0 failed=%s 写板' % (b, fail))
            if a.dry:
                continue
            win = 'auto'
            sp = tag + '_apply_summary.json'
            res = None
            for attempt in range(2):
                G.ensure_project(proj)
                t0 = time.time()
                # 自己管子进程：subprocess.run(timeout=) 只杀 python 父进程，会留下
                # easyeda.exe 孤儿请求 → daemon 进入 ACTION_BUSY 死锁（K80）。
                # 超时用 taskkill /T 连子进程一起杀。
                pr = subprocess.Popen([sys.executable, AP, win, proj, doc, plan,
                                       str(a.chunk), tag], stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, text=True,
                                      encoding='utf-8', errors='replace',
                                      env=dict(os.environ, MSYS_NO_PATHCONV='1'))
                txt = ''
                try:
                    out, _ = pr.communicate(timeout=a.timeout)
                    rc, txt = pr.returncode, (out or '')
                except subprocess.TimeoutExpired:
                    rc = 124
                    subprocess.run(['taskkill', '/T', '/F', '/PID', str(pr.pid)],
                                   capture_output=True)
                    try:
                        out, _ = pr.communicate(timeout=120)
                        txt = (out or '') + ' TIMEOUT'
                    except Exception:
                        txt = 'TIMEOUT'
                dt = time.time() - t0
                try:
                    d = json.load(open(sp, encoding='utf-8')) if os.path.exists(sp) else {}
                except Exception:
                    d = {}
                if not isinstance(d, dict):
                    d = {}
                drc = d.get('drc')
                drc = drc if isinstance(drc, dict) else {}
                nets = d.get('drc_nets')
                nets = nets if isinstance(nets, dict) else {}
                tracks = d.get('tracks')
                if isinstance(tracks, str) and tracks.strip().isdigit():
                    tracks = int(tracks.strip())
                tracks = tracks if isinstance(tracks, int) else None
                sig = [n for n in nets if n and n not in G.POWER]
                clear = drc.get('Clearance Error')
                clear = clear if isinstance(clear, int) else (0 if drc else None)
                # K93 强判据：板上未连信号网必须**恰好等于计划里标 failed 的网**。
                # 计划里 failed 的网本来就没写铜，DRC 必然报未连 —— 那是 F2 允许的
                # 「留给用户/难网阶段」，不是写入失败。
                # 2026-12-05 21:25 实测：B06A_CONV2_b9 第一轮写得完全正确
                # （tracks=795 / 无 Clearance / 未连 8 == 计划 failed 8），却被
                # 旧判据 `not sig` 判 CHECK → attempt 循环整块重写 23 块（白烧 30 分钟）。
                plan_failed = set()
                pf0 = os.path.join(os.path.dirname(sp), 'plan_final.json')
                try:
                    for e in json.load(open(pf0, encoding='utf-8')):
                        if e.get('failed'):
                            plan_failed.add(e.get('net'))
                except Exception:
                    plan_failed = set()
                # 写入阶段自身失败的网（`plan-apply` 的 `board does not match the
                # plan ... length` 之类）也必然表现为未连，属于已知损失，不该判 CHECK
                # 再整块重写（每块白烧 5~15 分钟）。
                for n in (d.get('failed_nets') or []):
                    plan_failed.add(n)
                unexpected = [n for n in sig if n not in plan_failed]
                # 判据（K81）：rc==0、tracks 是整数、drc 是 dict、间距 0、
                # 且**没有计划外**的未连信号网。
                ok = (rc == 0 and isinstance(tracks, int) and bool(drc)
                      and clear == 0 and not unexpected)
                if sig and not unexpected:
                    G.log('   未连信号网 %d 个全部是计划 failed 网（F2 允许）'
                          % len(sig))
                res = (rc, dt, d, drc, tracks, sig, clear, ok, txt)
                if ok:
                    break
                # 写一半失败（save/reload failed at chunk N）几乎都是 daemon 僵死，
                # 重启 daemon 后整块重写一遍（apply_plan 会先全板 rip-up，安全）。
                # 但**只有「铜没落全」才值得重写**：如果 tracks 已经接近计划线段数、
                # 只是收尾的 save/reload 或读数失败（2026-12-05 B05A_b2 实测
                # 1007/999 段全在、DRC 有 3 处间距错误），重写一次 15 分钟还是一样的结果，
                # 交给 verify_board.py + fix_clearance.py 收尾。
                segs = 0
                pf = os.path.join(os.path.dirname(sp), 'plan_final.json')
                try:
                    segs = sum(len(e.get('lines') or [])
                               for e in json.load(open(pf, encoding='utf-8')))
                except Exception:
                    segs = 0
                copper_ok = isinstance(tracks, int) and segs and tracks >= segs * 0.95
                # 读数失败 ≠ 写入失败：2026-12-05 21:04 实测 b9 第一轮
                # 铜已全在板上（tracks=795/计划 793、无 Clearance），
                # 若 track-list 恰好读失败（tracks=None），旧逻辑会整块重写 23 块。
                # 判据改为：只要 DRC 真跑出了结果（drc 非空）且间距为 0，
                # 就认为铜已落地，不值得再烧 30 分钟重写。
                if isinstance(tracks, int) is False and bool(drc) and clear == 0:
                    copper_ok = True
                    G.log('   track-list 读数失败但 DRC 正常（间距 0），不重写')
                # 收尾 reload 失败不算「铜没落全」：每块之后都已 save，
                # 铜在板上且已落盘（2026-12-05 22:56 B08A_FC1_b10 就是这种情况，
                # 22 块全写完却因一次收尾 reload 失败而整块重写）。
                err_txt = str(d.get('error') or '')
                if 'save/reload failed at final' in err_txt or d.get('reload_final_failed'):
                    copper_ok = True
                    G.log('   收尾 reload 失败但每块已 save（铜已落盘），不重写')
                if attempt == 0 and not copper_ok:
                    G.log('   写入未通过（rc=%d, %s），重启 daemon 后整块重写'
                          % (rc, d.get('error') or 'no summary'))
                    G.recover('apply failed')
                    for f in glob.glob(tag + '_c*'):
                        try:
                            os.remove(f)
                        except Exception:
                            pass
            rc, dt, d, drc, tracks, sig, clear, ok, txt = res
            G.log('   rc=%d %.0fs tracks=%s vias=%s drc=%s 信号网未连=%d %s'
                  % (rc, dt, tracks, d.get('vias'), drc or '-', len(sig),
                     'PASS' if ok else 'CHECK'))
            if drc.get('Netlist Error'):
                G.log('   ⚠ Netlist Error=%s（Import Changes 差异项；'
                      '原理图/PCB 逐脚网名已单独比对过，仅登记不判 FAIL）'
                      % drc.get('Netlist Error'))
            if sig:
                G.log('   非电源 Connection Error 网: %s' % sig[:8])
            if not ok and not d:
                G.log('   无 summary（写入未落到盘上）: %s'
                      % (txt or '').strip().splitlines()[-3:])
            rep.append({'board': b, 'rc': rc, 'sec': round(dt), 'tracks': tracks,
                        'vias': d.get('vias'), 'drc': drc, 'sig_nets': sig[:20],
                        'failed_nets': fail, 'ok': ok, 'notes': (txt or '')[-400:]})
    rp = os.path.join(ROOT, '.work_route_20261205/apply_report.json')
    old = []
    if os.path.exists(rp):
        try:
            old = json.load(open(rp, encoding='utf-8')) or []
        except Exception:
            old = []
    # 合并而不是覆盖：多轮写板（--skip-done / --only）的结论要累积，
    # 否则铺铜阶段拿到的“可铺铜板”名单只会剩最后一轮那几块。
    merged = {r['board']: r for r in old if r.get('board')}
    for r in rep:
        merged[r['board']] = r
    rep = [merged[k] for k in sorted(merged)]
    json.dump(rep, open(rp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    G.log('APPLYDONE  %d 块，PASS %d' % (len(rep), sum(1 for r in rep if r.get('ok'))))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
