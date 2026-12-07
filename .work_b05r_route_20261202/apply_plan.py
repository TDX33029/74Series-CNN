#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generic crash-tolerant plan-apply for any project/board.

usage: apply_plan.py <window> <project_uuid> <pcb_uuid> <plan.json> [chunk] [tag]
Does: project open -> doc open -> save+reload preamble -> chunks (apply+save+reload)
      -> final save/reload -> track/via counts -> DRC summary.
Writes <tag>_apply_summary.json next to the plan file.
"""
import json, os, subprocess, sys, time, collections

LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')

# 长跑时窗口 id 会变（daemon 每次重连都换）。`win` 变量在这里是**共享的**，
# 由 _refresh_win() 在检测到 `is not connected` 时就地更新，后续所有调用自动用新 id。
_WIN = {'id': None}


def _refresh_win():
    """重新解析当前活着的窗口 id（只认我们自己的工程，绝不返回 BM1746N1）。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from win import live_window
    try:
        _WIN['id'] = live_window()
        return _WIN['id']
    except Exception as e:
        print('   !! 无法解析活窗口: %s' % e, flush=True)
        return None


def run(args, out=None, timeout=900):
    t0 = time.time()
    # 把调用方传进来的 window id 换成当前活的那个
    if _WIN['id'] and '--window' in args:
        i = args.index('--window')
        if i + 1 < len(args) and args[i + 1] != _WIN['id']:
            args = list(args)
            args[i + 1] = _WIN['id']
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        rc, so, se = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
    txt = so + ('\n' + se if se and se.strip() else '')
    # 窗口 id 变了就重新解析一次，然后**把这条命令重跑一遍**（K105）。
    if 'is not connected' in txt or 'STALE_WINDOW' in txt:
        print('   window 失效，重新解析后重试', flush=True)
        new = _refresh_win()
        if new:
            args2 = list(args)
            if '--window' in args2:
                args2[args2.index('--window') + 1] = new
            try:
                r = subprocess.run(['easyeda'] + args2, capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', env=ENV,
                                   timeout=timeout)
                rc, so, se = r.returncode, r.stdout, r.stderr
                txt = so + ('\n' + se if se and se.strip() else '')
            except subprocess.TimeoutExpired as e:
                rc, se = 124, 'TIMEOUT'
                txt = (e.stdout or '') + 'TIMEOUT'
    if out:
        open(out, 'w', encoding='utf-8').write(txt)
    return rc, txt, time.time() - t0


def jl(path):
    s = open(path, encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json in ' + path)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def jl_txt(s):
    """从 CLI 的原始 stdout 里抠 JSON（前面可能混了提示行）。"""
    i = s.find('{')
    if i < 0:
        return None
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='apply'):
        return _main()


def _main():
    win, proj, pcb, plan_path = sys.argv[1:5]
    # 无论调用方传什么（'auto' 或某个具体 id），都以**现场活窗口**为准，
    # 并记进 _WIN 供 run() 在 id 失效时替换（K105）。
    _WIN['id'] = None
    live = _refresh_win()
    if live:
        if win != 'auto' and win != live:
            print('  传入窗口 %s 已失效，改用活窗口 %s' % (win[:8], live[:8]), flush=True)
        win = live
    elif win == 'auto':
        print('  !! auto 解析不到活窗口', flush=True)
        return 1
        print('live window', win, flush=True)
    CHUNK = int(sys.argv[5]) if len(sys.argv) > 5 else 15
    tag = sys.argv[6] if len(sys.argv) > 6 else os.path.splitext(plan_path)[0]
    log = lambda s: print(s, flush=True)
    plan = [e for e in json.load(open(plan_path, encoding='utf-8'))
            if not e.get('failed') and e.get('lines')]
    # `plan-apply` 只认 `--project-uuid`，其它子命令（save/doc/drc）用 `--project`。
    # 旧代码把带 `--project` 的 common 又拼在 `--project-uuid` 后面，于是
    # plan-apply 收到**两个互相冲突的工程参数**，表现为直接不返回
    # （2026-12-05 实测：B06A_CONV2_b9 的 c00 卡死 3×1500s；手工只带
    # `--project-uuid` 单发立刻成功 passes=1 / viasCreated=5）。这是 K107。
    common = ['--doc', pcb, '--project', proj, '--window', win]
    base = ['--doc', pcb, '--project-uuid', proj, '--window', win, '--layer-map', LAP]
    def wait_ready(tag2, tries=12, gap=15):
        """reload/open 之后**必须**等引擎真的可读再继续。

        2026-12-05 实测（B06A_CONV2_b9）：`doc reload` 返回 `✓ reloaded pcb ...`，
        紧接着的 plan-apply **一次都不返回**（3 次重试 × 1500s 全耗光），
        从外面看就是「写板卡死」。reload 本身是一次文档转换，引擎要结算回读；
        这期间任何带 `--doc` 的写调用都会撞上 `being verified` 守卫。
        判定可读用 `doc ready`，它不写引擎、只探测。
        """
        for k in range(tries):
            rc, so, dt = run(['doc', 'ready'] + common, out=tag2 + '_ready%d.txt' % k,
                             timeout=180)
            if rc == 0 and ('is readable' in so or 'stable components' in so):
                return True
            time.sleep(gap)
        return False

    rec = {'plan': plan_path, 'pcb': pcb, 'nets': len(plan), 'chunks': []}
    log(f'=== {pcb} nets={len(plan)} chunk={CHUNK}')
    # 只有在工程/文档确实不是目标时才做 open/switch。
    # 2026-12-05 实测：对「已经打开且就在前台」的工程反复 project.open 是最容易
    # wedge 连接器的动作（got no answer within 58000ms / context deadline exceeded），
    # 而且它本身没有任何收益。
    def cur_ctx():
        rc, so, dt = run(['project', 'info', '--window', win], timeout=300)
        try:
            j = jl_txt(so)
            c = (j or {}).get('context') or {}
            return c.get('projectUuid'), c.get('documentUuid'), dt
        except Exception:
            return None, None, dt

    cproj, cdoc, cdt = cur_ctx()
    if cproj == proj:
        log(f'  project 已是前台 ({cdt:.0f}s)，跳过 project open')
    else:
        rc, so, dt = run(['project', 'open', '--window', win, '--project-uuid', proj,
                          '--allow-discard-unsaved', '--skip-version-check'], timeout=600)
        log(f'  project open rc={rc} {dt:.0f}s')
        if rc != 0:
            rec['error'] = so[-200:]
            json.dump(rec, open(tag + '_apply_summary.json', 'w', encoding='utf-8'))
            return 1
        cdoc = None
    if cdoc == pcb:
        log('  doc 已是目标页，跳过 doc open')
    else:
        rc, so, dt = run(['doc', 'open', pcb, '--project', proj, '--window', win], timeout=600)
        log(f'  doc open rc={rc} {dt:.0f}s')
        if rc == 0:
            # open 也是一次文档转换，同样要等 readable 才敢写（K106）
            ok_ready = wait_ready(tag + '_openready')
            log('  doc open 后引擎就绪: %s' % ok_ready)
        if rc != 0:
            rec['error'] = 'doc open: ' + so[-200:]
            json.dump(rec, open(tag + '_apply_summary.json', 'w', encoding='utf-8'))
            return 1

    def save_reload(t):
        for k in range(3):
            rc, _, dt = run(['pcb', 'save'] + common, out=t + '_save.txt')
            if rc == 0:
                break
            time.sleep(15)
        for k in range(3):
            rc, _, dt = run(['doc', 'reload'] + common, out=t + '_reload.txt', timeout=600)
            if rc == 0:
                # reload 成功 ≠ 引擎可写，必须探到 readable 为止（K106）
                return wait_ready(t)
            time.sleep(15)
        return False

    def save_only(t):
        """只存盘、不重载。每块之后重载一次要 40~80 s，而且实测
        `save/reload failed at chunk N` 就是重载链把 daemon 卡死的。
        引擎状态落后时 apply() 会按 K52 自己 reload 再重试。"""
        for k in range(3):
            rc, _, dt = run(['pcb', 'save'] + common, out=t + '_save.txt')
            if rc == 0:
                return True
            time.sleep(10)
        return False

    def apply(nets, t):
        cp = t + '_chunk.json'
        json.dump(nets, open(cp, 'w', encoding='utf-8'))
        for attempt in range(3):
            rc, so, dt = run(['pcb', 'plan-apply', '--plan', cp] + base + ['--passes', '2'],
                             out=t + '_apply.json', timeout=1500)
            if rc == 0:
                try:
                    a = jl(t + '_apply.json')
                    log(f'   {os.path.basename(t)} ok={a.get("ok")} '
                        f'lines={a.get("linesCreated")} vias={a.get("viasCreated")} {dt:.0f}s')
                    # K159（2026-12-07）：`ok:false` 里有一类是纯 `kind=length`
                    # 的长度核对差异 —— 计划含 45° 折线与共线重叠段，EDA 归一化后
                    # 长度必然对不上，但铜**全写进去了**（otherNetsIntact=true）。
                    # 当失败处理会让整块落进逐网重试，每块板白烧 30~60 分钟。
                    # 长度差异交给后面的 track 数 + 真实 DRC 判。
                    mm = a.get('mismatches') or []
                    if (not a.get('ok')) and mm and a.get('otherNetsIntact') and \
                       all(m.get('kind') == 'length' for m in mm):
                        log('   length-only mismatch tolerated (%d 处)，铜已写入' % len(mm))
                        return True, a
                    return bool(a.get('ok')), a
                except Exception as e:
                    log(f'   {os.path.basename(t)} parse {e}')
            else:
                log(f'   {os.path.basename(t)} rc={rc} {dt:.0f}s ' + so[-120:].replace('\n', ' '))
                # K159：CLI 在 `ok:false` 时返回 rc=1，所以长度核对差异会走到这里。
                # 纯 length 差异 + otherNetsIntact ⇒ 铜已全写入，放行。
                try:
                    a = jl(t + '_apply.json')
                    mm = a.get('mismatches') or []
                    if mm and a.get('otherNetsIntact') and \
                       all(m.get('kind') == 'length' for m in mm) and \
                       (a.get('linesCreated') or 0) > 0:
                        log('   length-only mismatch tolerated (%d 处)，铜已写入' % len(mm))
                        return True, a
                except Exception:
                    pass
                # K52：引擎状态比盘上旧时报 board does not match the plan，
                # 这时 reload 一次立刻就好；不必每块都 reload。
                if 'does not match the plan' in so or 'staleRisk' in so:
                    log('     plan mismatch -> doc reload 后重试')
                    run(['doc', 'reload'] + common, out=t + '_reload_retry.txt', timeout=600)
            time.sleep(10)
        return False, None

    # plan-apply only rewrites the copper of the nets listed in the plan; copper
    # left behind by an earlier partial apply (nets that are now failed/empty)
    # stays on the board and collides with the new routing.  Always wipe all
    # routing, then apply the whole plan from a clean board.
    rc, so, dt = run(['pcb', 'rip-up'] + common, out=tag + '_ripup.txt', timeout=900)
    log(f'  rip-up(all) rc={rc} {dt:.0f}s')
    rec['ripup_rc'] = rc
    if rc != 0:
        log('  WARN rip-up failed: ' + so[-160:].replace('\n', ' '))
    else:
        try:
            a = jl(tag + '_ripup.txt')
            rec['ripup'] = {k: a.get(k) for k in ('tracks', 'vias', 'removed', 'ok')}
            log('  rip-up ' + str(rec['ripup']))
        except Exception:
            pass
    save_reload(tag + '_pre')
    chunks = [plan[k:k + CHUNK] for k in range(0, len(plan), CHUNK)]
    bad = []
    for ci, ch in enumerate(chunks):
        t = f'{tag}_c{ci:02d}'
        ok, a = apply(ch, t)
        if not ok:
            log(f'  chunk {ci} failed -> per-net retry')
            for e in ch:
                ok1, _ = apply([e], t + '_s')
                if not ok1:
                    bad.append(e['net'])
                    log('   FAILED-NET ' + e['net'])
        if not save_only(t):
            rec['error'] = f'save failed at chunk {ci}'
            break
    rec['failed_nets'] = bad
    # 全部块写完再 reload 一次，让 track/via/DRC 读到最新引擎状态。
    # ⚠ 收尾 reload 失败**不代表铜没写进去**：每块之后都已经 `save` 过，
    # 铜在板上且已落盘。2026-12-05 22:56 实测 B08A_FC1_b10 全部 22 块写完、
    # 每块都 save 成功，仅这一次收尾 reload 失败，就被旧逻辑判成
    # `save/reload failed at final` → 整块重写 22 块（白烧 15 分钟）。
    # 现在：失败只登记 `reload_final_failed`，不设 error，让后面的
    # track/via/DRC 自己重试（它们各有 3 次）。
    if not rec.get('error') and not save_reload(tag + '_post'):
        rec['reload_final_failed'] = True
        log('  ⚠ 收尾 reload 失败（铜已 save，不重写；后续读数会自行重试）')
    # 🚨 板上若已有铺铜**定义**（GND/+5V/+VLED，F1 的层分配），
    # plan-apply 只写走线，**不会重算铺铜**。旧的 poured 铜多边形会与新走线重叠，
    # DRC 于是报几百处 `Copper Region(Filled) vs Track` 的 Clearance Error
    # （2026-12-05 实测：B08A_FC1_b4 报 3199 处、b11 报 349 处，全部是这一类）。
    # 铺铜定义本身是对的（正好 6 个：L1/L15/L17 GND、L2/L16 +5V、L18 +VLED），
    # 所以正确处置是 **pour-rebuild 让铺铜跟随新走线重算**，而不是删掉铺铜。
    rc, so, dt = run(['pcb', 'pour-list'] + common, out=tag + '_pours.json', timeout=600)
    npours = 0
    try:
        pl = jl(tag + '_pours.json')
        arr = pl.get('result') or pl
        if isinstance(arr, dict):
            arr = arr.get('pours') or arr.get('list') or []
        npours = len(arr) if isinstance(arr, list) else 0
    except Exception:
        npours = 0
    rec['pours'] = npours
    if npours:
        rc, so, dt = run(['pcb', 'pour-rebuild'] + common,
                         out=tag + '_pour_rebuild.json', timeout=2400)
        log(f'  pour-rebuild（{npours} 个铺铜）rc={rc} {dt:.0f}s')
        rec['pour_rebuild_rc'] = rc
        if rc == 0:
            save_reload(tag + '_pourpost')
    else:
        log('  无铺铜定义，跳过 pour-rebuild')
    rc, so, dt = run(['pcb', 'track-list'] + common, out=tag + '_tracks.json', timeout=600)
    rc2, so2, _ = run(['pcb', 'via-list'] + common, out=tag + '_vias.json', timeout=600)
    try:
        rec['tracks'] = jl(tag + '_tracks.json')['result']['count']
        rec['vias'] = jl(tag + '_vias.json')['result']['count']
    except Exception as e:
        rec['tracks'] = rec['vias'] = f'err {e}'
    log(f'  tracks/vias {rec["tracks"]}/{rec["vias"]}')
    rc, so, dt = run(['pcb', 'drc'] + common, out=tag + '_drc.json', timeout=3000)
    try:
        d = jl(tag + '_drc.json')
        c = collections.Counter()
        nets = collections.Counter()

        def walk(n):
            if isinstance(n, dict):
                if isinstance(n.get('errorType'), str):
                    c[n['errorType']] += 1
                    if n['errorType'] == 'Connection Error':
                        nets[n.get('net')] += 1
                for v in n.values():
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)
        walk(d.get('result'))
        rec['drc'] = dict(c)
        rec['drc_nets'] = dict(nets)
    except Exception as e:
        rec['drc'] = f'err {e}'
    log('  drc ' + str(rec.get('drc')))
    json.dump(rec, open(tag + '_apply_summary.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
