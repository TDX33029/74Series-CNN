#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全量残网处理（用户 2026-12-09 授权：EDA 空闲、邻网随便改、本地并发规划）。

流程（每一步都可独立复核）：
  scan   现场取快照 + 原生 DRC（串行、持锁），产物 dumps_now/<b>.json、res_now.json
  route  离线重布：seed = 现场铜（保证已布通的网不丢），--only 残网 + --rip-any
         （允许撕邻网；撕掉的邻网会被重布，重布失败则回退到种子几何）
  diff   计划 vs 种子 → 变化的网（写板只写这些网）
  verify 离线 verify_plan 全板复核（errors=0 才许写）
  apply  串行写回 EDA（只写变化网，≤6 网/块）

usage:
  python work/res_all.py list
  python work/res_all.py scan  [--boards a,b]
  python work/res_all.py route <board> [--time 7200] [--tight]
  python work/res_all.py diff  <board>
  python work/res_all.py verify <board>
  python work/res_all.py apply <board>
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as P                                # noqa: E402
import status_live as S                                 # noqa: E402
from edalock import eda_lock                            # noqa: E402

ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
DUMPS = '.work_route_20261205/dumps_now'
OUTD = '.work_route_20261205/out_all'
RES_NOW = '.work_route_20261205/res_now.json'
L2I = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
I2L = {v: k for k, v in L2I.items()}
BOARD_H = 3228.3465


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


# ---------------------------------------------------------------- residual list
def residuals():
    """{board: [未连信号网]}；优先现场 res_now，其次 status_live，再 drc_sweep。"""
    acc = {}
    for f in (RES_NOW, '.work_route_20261205/status_live.json',
              '.work_route_20261205/drc_sweep.json'):
        if not os.path.exists(f):
            continue
        d = json.load(open(f, encoding='utf-8')) or {}
        for b, v in d.items():
            if not isinstance(v, dict) or b in acc:
                continue
            nets = v.get('unconnected_sig') or []
            if nets:
                acc[b] = sorted(set(nets))
    return acc


# ---------------------------------------------------------------- EDA snapshot
def _fix_slivers(raw):
    """K82 的修正版：这些焊盘的 `shape[1]` 是**宽度以 mm 记录**、`shape[2]` 是高度 mil。

    实测 B12-1_HOSTIO（205 个）：`['ELLIPSE',1.6,63] → 63×63`、
    `['OVAL',1.46,71.9] → 57.5×71.9`、`['ELLIPSE',1.2,47.2] → 47.2×47.2`，
    与同封装正常板的 57.6×71.9 完全吻合。
    `width/height` 是**旋转后实测**（verify_plan 口径），`shape` 存未旋转尺寸，
    所以 rot%180==90 时 width/height 要交换（实测 U10009 全部 rot=90）。
    """
    n = 0
    for c in raw.get('components') or []:
        for p in c.get('pads') or []:
            sh = p.get('shape') or []
            if len(sh) >= 3:
                a, b = float(sh[1]), float(sh[2])
                if a < 5 <= b:
                    u = round(a * 39.3701, 1)       # mm → mil
                    sh[1], sh[2] = u, b
                    w, h = (b, u) if int(round(p.get('rotation') or 0)) % 180 == 90 \
                        else (u, b)
                    p['width'], p['height'] = w, h
                    n += 1
    return n


def _norm_y(raw):
    """把负 Y 资料原点平移到 0..BOARD_H（路由器/校验器只认这个范围）。

    返回平移量 dy（0 表示无需平移）；同时把所有坐标改到归一化空间，
    写回 EDA 时 apply() 会用 dy 反向平移计划。
    """
    ol = raw.get('outline') or {}
    bb = ol.get('centerlineBBox') or ol.get('bbox') or {}
    miny = float(bb.get('minY', 0.0) or 0.0)
    maxy = float(bb.get('maxY', 0.0) or 0.0)
    if miny >= -1.0 and maxy > 100.0:
        return 0.0
    dy = BOARD_H - (maxy - miny) - miny      # → 下边落在 0
    if abs(dy) < 1.0:
        return 0.0
    for c in raw.get('components') or []:
        c['y'] = float(c['y']) + dy
        for p in c.get('pads') or []:
            p['y'] = float(p['y']) + dy
    for l in raw['copper']['lines']:
        l['startY'] = float(l['startY']) + dy
        l['endY'] = float(l['endY']) + dy
    for v in raw['copper']['vias']:
        v['y'] = float(v['y']) + dy
    if bb:
        bb['minY'] = miny + dy
        bb['maxY'] = maxy + dy
        if 'centerlineBBox' in ol:
            ol['centerlineBBox'] = bb
        else:
            ol['bbox'] = bb
    for q in raw.get('poured') or []:
        for k in ('points', 'polygon'):
            pass
    return dy


def do_scan(boards):
    os.makedirs(DUMPS, exist_ok=True)
    w = P.window()
    if not w:
        log('!! 无窗口')
        return 2
    res = {}
    if os.path.exists(RES_NOW):
        res = json.load(open(RES_NOW, encoding='utf-8')) or {}
    todo = sorted(boards, key=lambda b: (P.resolve(b)[0], b))
    done_ok = 0
    with eda_lock(timeout=28800, tag='res-scan'):
        cur_proj = None
        for i, b in enumerate(todo, 1):
            proj, pcb = P.resolve(b)
            base = ['--doc', pcb, '--project', proj, '--window', w]
            if proj != cur_proj:
                P.call(['project', 'open', '--project-uuid', proj,
                        '--allow-discard-unsaved', '--skip-version-check',
                        '--window', w], 900)
                time.sleep(2)
                cur_proj = proj
            if not P.open_doc_api(pcb, w):
                log('  [%d/%d] %-18s !! 打开文档失败' % (i, len(todo), b))
                continue
            raw = P.snapshot(base)
            sl = _fix_slivers(raw)
            dy = _norm_y(raw)
            raw['_norm'] = {'dy': dy}
            json.dump(raw, open(os.path.join(DUMPS, b + '.json'), 'w',
                                encoding='utf-8'), ensure_ascii=False)
            d = S.drc(w, pcb)
            d['at'] = time.strftime('%Y-%m-%d %H:%M')
            d['dump'] = os.path.join(DUMPS, b + '.json')
            d['slivers_fixed'] = sl
            d['dy'] = dy
            res[b] = d
            json.dump(res, open(RES_NOW, 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            log('  [%d/%d] %-18s 线%d 孔%d 器件%d %s 信号残网%d %s%s'
                % (i, len(todo), b, len(raw['copper']['lines']),
                   len(raw['copper']['vias']), len(raw['components']),
                   json.dumps(d.get('counts') or {}, ensure_ascii=False),
                   len(d.get('unconnected_sig') or []), d.get('status'),
                   (' dy=%.1f' % dy) if dy else ''))
            done_ok += 1
    log('scan 完成 %d/%d' % (done_ok, len(todo)))
    return 0


# ---------------------------------------------------------------- seed / route
def seed_from_dump(dump):
    """现场铜 → plan 格式（seed）。Layer 用 0 基索引（EDA id 1/2/15..18）。"""
    bynet = {}
    for l in dump['copper']['lines']:
        n = l.get('net') or ''
        if not n:
            continue
        bynet.setdefault(n, {'lines': [], 'vias': []})
        try:
            li = L2I[int(l['layer'])]
        except (KeyError, ValueError):
            continue
        bynet[n]['lines'].append(dict(Layer=li, X1=float(l['startX']),
                                      Y1=float(l['startY']),
                                      X2=float(l['endX']), Y2=float(l['endY'])))
    for v in dump['copper']['vias']:
        n = v.get('net') or ''
        if not n:
            continue
        bynet.setdefault(n, {'lines': [], 'vias': []})
        bynet[n]['vias'].append([float(v['x']), float(v['y'])])
    return [dict(net=n, width=10, lines=e['lines'], vias=e['vias'], failed=False)
            for n, e in bynet.items()]


def _verify(dump_p, plan_p, out_p):
    """跑 verify_plan，返回 (含 clearance 的错误列表, 全部错误数, 摘要)。"""
    r = subprocess.run([sys.executable, VERIFY, '--dump', dump_p, '--plan', plan_p,
                        '--out', out_p], capture_output=True, text=True,
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    try:
        v = json.load(open(out_p, encoding='utf-8'))
    except Exception:
        return None, None, (r.stdout or '')[-200:]
    errs = v.get('errors') or []
    cl = [e for e in errs if 'clearance' in e]
    return cl, len(errs), v


def do_route(b, tmax=7200, iters=4, tight=False, nets=None, scratch=False):
    explicit = list(nets) if nets else None
    if nets is None:
        nets = residuals().get(b)
    if not nets:
        log('%s 无残网' % b)
        return 0
    dump_p = os.path.join(DUMPS, b + '.json')
    if not os.path.exists(dump_p):
        log('!! 缺现场快照：先 scan')
        return 3
    dump = json.load(open(dump_p, encoding='utf-8'))
    # K64：单焊盘网不需要布线（另一端在别的板/图纸上），不能算残网。
    pc = {}
    for c in dump['components']:
        for p in c.get('pads') or []:
            n = p.get('net') or ''
            if n:
                pc[n] = pc.get(n, 0) + 1
    solo = [n for n in nets if pc.get(n, 0) < 2] if explicit is None else []
    if explicit is None:
        nets = [n for n in nets if pc.get(n, 0) >= 2]
    if solo:
        log('%s 单焊盘网 %d 个（无需布线）：%s' % (b, len(solo), ','.join(solo)[:120]))
    if not nets:
        log('%s 剩余全是单焊盘网，无需布线' % b)
        return 0
    out = os.path.join(OUTD, b)
    os.makedirs(out, exist_ok=True)
    seed = seed_from_dump(dump)
    json.dump(seed, open(os.path.join(out, 'seed.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    only_p = os.path.join(out, 'only.json')
    json.dump(nets, open(only_p, 'w', encoding='utf-8'), ensure_ascii=False)
    env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0',
               ROUTE_ORDER='short', ROUTE_STEP='10', ROUTE_MAX_EXPAND='8000000')
    if tight:
        # K63/K67：补布允许收紧模型，避免贴焊盘 5.4mil（正常整板不能用）
        env.update(ROUTE_PAD_INFLATE='12', ROUTE_TRACK_INFLATE='14.5',
                   ROUTE_VIA_TRK_INFLATE='23')
    log('%s 残网 %d：%s' % (b, len(nets), ','.join(nets[:5])))
    lp = os.path.join(out, 'route.log')
    t0 = time.time()
    with open(lp, 'w', encoding='utf-8') as f:
        cmd = [sys.executable, ROUTER, '--model', dump_p,
               '--out', os.path.join(out, 'plan_r1.json'),
               '--report', os.path.join(out, 'rep_r1.json'),
               '--iters', str(iters), '--time', str(tmax)]
        if scratch:
            # 整板从零重布（K94 的已验证路径）：rip-any 撕邻网后若回退的铜与
            # 新铜重叠（新增间距 31~101 处），说明局部改不收敛，只能整板重来。
            cmd += ['--rip-max', '16']
        else:
            cmd += ['--seed', os.path.join(out, 'seed.json'),
                    '--only', only_p, '--rip-any', '--rip-max', '16']
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
        rc = p.wait()
    log('%s router rc=%s %ds' % (b, rc, time.time() - t0))
    plan_p = os.path.join(out, 'plan_r1.json')
    if not os.path.exists(plan_p):
        log('!! 无计划产出（看 route.log 末行）')
        return 4
    plan = json.load(open(plan_p, encoding='utf-8'))
    got = {e['net'] for e in plan
           if not e.get('failed') and (e.get('lines') or e.get('vias'))}
    ok = [n for n in nets if n in got]
    log('%s 补通 %d/%d 剩余 %s' % (b, len(ok), len(nets),
                                  ','.join(n for n in nets if n not in got)[:160]))
    # 基线：现场铜本身的间距错误（原生 DRC=0 时仍可能有 5.3x 这类模型误差），
    # 只要求「新计划不比现场铜更差」——新增错误必须为 0。
    bcl, btot, _ = _verify(dump_p, os.path.join(out, 'seed.json'),
                           os.path.join(out, 'ver_seed.json'))
    ncl, ntot, v = _verify(dump_p, plan_p, os.path.join(out, 'ver_r1.json'))
    if ncl is None:
        log('!! verify 没出结果')
        return 5
    new = [e for e in ncl if e not in (bcl or [])]
    log('%s 间距：现场基线 %d / 新计划 %d / 新增 %d；min_pad=%s min_trk=%s'
        % (b, len(bcl or []), len(ncl), len(new),
           (v or {}).get('min_pad_clearance'), (v or {}).get('min_track_clearance')))
    for e in new[:6]:
        log('   NEW %s' % e)
    json.dump({'baseline': len(bcl or []), 'planned': len(ncl),
               'new': new}, open(os.path.join(out, 'clearance_gate.json'), 'w',
                                 encoding='utf-8'), ensure_ascii=False, indent=1)
    do_diff(b, quiet=True)
    return 0


# ---------------------------------------------------------------- diff / verify
def _geo(e):
    return (sorted(tuple(round(x, 2) for x in (s['Layer'], s['X1'], s['Y1'],
                                               s['X2'], s['Y2']))
                   for s in e.get('lines') or []),
            sorted((round(v[0], 2), round(v[1], 2)) for v in e.get('vias') or []))


def do_diff(b, quiet=False):
    out = os.path.join(OUTD, b)
    seed_p = os.path.join(out, 'seed.json')
    plan_p = os.path.join(out, 'plan_r1.json')
    if not (os.path.exists(seed_p) and os.path.exists(plan_p)):
        log('!! 缺 seed/plan')
        return 3
    seed = {e['net']: e for e in json.load(open(seed_p, encoding='utf-8'))}
    plan = {e['net']: e for e in json.load(open(plan_p, encoding='utf-8'))}
    changed = []
    for n, e in plan.items():
        s = seed.get(n)
        if s is None:
            if e.get('lines') or e.get('vias'):
                changed.append(n)
            continue
        if e.get('failed'):
            continue                       # 计划里 failed 的网不写
        if _geo(e) != _geo(s):
            changed.append(n)
    dropped = [n for n in seed if n in plan and plan[n].get('failed')]
    json.dump(sorted(changed), open(os.path.join(out, 'changed.json'), 'w',
                                    encoding='utf-8'), ensure_ascii=False)
    if not quiet:
        log('%s 变化网 %d：%s' % (b, len(changed), ','.join(sorted(changed))[:300]))
        if dropped:
            log('!! 有 %d 个种子网在计划里变成 failed（不该发生）：%s'
                % (len(dropped), ','.join(dropped)[:200]))
    return 0


def do_verify(b):
    out = os.path.join(OUTD, b)
    dump_p = os.path.join(DUMPS, b + '.json')
    plan_p = os.path.join(out, 'plan_r1.json')
    r = subprocess.run([sys.executable, VERIFY, '--dump', dump_p, '--plan', plan_p,
                        '--out', os.path.join(out, 'ver_full.json')],
                       capture_output=True, text=True,
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    print((r.stdout or '')[-600:])
    print((r.stderr or '')[-300:])
    return r.returncode


def _merge_collinear(lines):
    """合并同层共线重叠/相接线段（plan-apply 的长度核对按合并后的铜算）。

    不合并时 EDA 合并重叠段后 `actualMil < expectedMil`，写入返回
    `ok:false, reconciled:false, kind:"length"`，会被误判成写失败（K115 同源）。
    """
    by = {}
    out = []
    seen = set()
    for ln in lines:
        L = ln['Layer']
        x1, y1, x2, y2 = (round(float(ln['X1']), 3), round(float(ln['Y1']), 3),
                          round(float(ln['X2']), 3), round(float(ln['Y2']), 3))
        if abs(y1 - y2) < 1e-6:
            by.setdefault((L, 'H', y1), []).append((min(x1, x2), max(x1, x2)))
        elif abs(x1 - x2) < 1e-6:
            by.setdefault((L, 'V', x1), []).append((min(y1, y2), max(y1, y2)))
        else:
            k = (L, x1, y1, x2, y2)
            k2 = (L, x2, y2, x1, y1)
            if k in seen or k2 in seen:
                continue
            seen.add(k)
            out.append(dict(Layer=L, X1=x1, Y1=y1, X2=x2, Y2=y2))
    for (L, kind, c), ivs in by.items():
        ivs.sort()
        merged = []
        for a, b in ivs:
            if merged and a <= merged[-1][1] + 1e-6:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for a, b in merged:
            if b - a < 1e-6:
                continue
            if kind == 'H':
                out.append(dict(Layer=L, X1=a, Y1=c, X2=b, Y2=c))
            else:
                out.append(dict(Layer=L, X1=c, Y1=a, X2=c, Y2=b))
    return out


def do_apply(b):
    out = os.path.join(OUTD, b)
    ch = os.path.join(out, 'changed.json')
    if not os.path.exists(ch):
        log('!! 缺 changed.json')
        return 3
    nets = json.load(open(ch, encoding='utf-8'))
    if not nets:
        log('%s 没有变化网，跳过' % b)
        return 0
    # 归一化空间 → EDA 空间（负 Y 原点的板要平移回去）
    dump = json.load(open(os.path.join(DUMPS, b + '.json'), encoding='utf-8'))
    dy = float((dump.get('_norm') or {}).get('dy') or 0.0)
    plan = json.load(open(os.path.join(out, 'plan_r1.json'), encoding='utf-8'))
    n0 = sum(len(e.get('lines') or []) for e in plan)
    for e in plan:
        e['lines'] = _merge_collinear(e.get('lines') or [])
    n1 = sum(len(e.get('lines') or []) for e in plan)
    if n1 != n0:
        log('%s 归一化：线段 %d → %d（合并共线重叠）' % (b, n0, n1))
    if abs(dy) > 1e-6:
        for e in plan:
            for ln in e.get('lines') or []:
                ln['Y1'] = float(ln['Y1']) - dy
                ln['Y2'] = float(ln['Y2']) - dy
            for v in e.get('vias') or []:
                v[1] = float(v[1]) - dy
        log('%s 计划 Y 反平移 -%.1f mil' % (b, dy))
    plan_p = os.path.join(out, 'plan_apply.json')
    json.dump(plan, open(plan_p, 'w', encoding='utf-8'), ensure_ascii=False)
    log('%s 写回 %d 个网' % (b, len(nets)))
    r = subprocess.run([sys.executable, 'work/apply_nets.py', b, plan_p,
                        '--chunk', '4', '--only', ch],
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    if r.returncode == 0:
        do_check(b, True)          # pour-rebuild + 原生 DRC（K113）
        # 写成功标记：pipe.apply-loop 靠 applied.json 判断，否则会把成功当失败反复重写
        d = (json.load(open(RES_NOW, encoding='utf-8')) or {}).get(b) or {}
        json.dump({'at': time.strftime('%Y-%m-%d %H:%M'),
                   'counts': d.get('counts') or {},
                   'sig': d.get('unconnected_sig') or []},
                  open(os.path.join(out, 'applied.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    return r.returncode


def do_check(b, do_pour=True):
    """写板后复核：铺铜间距升到 10mil + pour-rebuild（最多 2 轮）→ DRC。

    - K113：有铺铜的板写完必须 rebuild，否则报几百处 `Copper Region(Filled) vs Track`。
    - 实测 teardrop 是 rebuild 末尾才生成的，第一次 rebuild 后仍有 4~18 处
      `Copper Region(Filled) to TearDrop`（0.207~0.232mm < 0.254mm 的铜厚规则）；
      把铺铜间距**升到 10 mil**（=0.254mm，CLI 的 raise-only 语义，只升不降）
      再重建一次即归零。
    """
    w = P.window()
    if not w:
        log('!! 无窗口')
        return 2
    proj, pcb = P.resolve(b)
    base = ['--doc', pcb, '--project', proj, '--window', w]
    dump = json.load(open(os.path.join(DUMPS, b + '.json'), encoding='utf-8'))
    npour = len(dump.get('poured') or [])
    with eda_lock(timeout=14400, tag='res-check'):
        P.call(['project', 'open', '--project-uuid', proj,
                '--allow-discard-unsaved', '--skip-version-check',
                '--window', w], 900)
        time.sleep(1)
        if not P.open_doc_api(pcb, w):
            log('!! 打开文档失败')
            return 3
        if npour and do_pour:
            rc, so = P.call(['pcb', 'drc-rules-set', '--pour-clearance', '10'] + base, 600)
            log('%s 铺铜间距 → 10mil rc=%s' % (b, rc))
            d = {}
            for k in range(2):
                rc, so = P.call(['pcb', 'pour-rebuild'] + base, 2400)
                P.save_ok(base)
                P.call(['doc', 'reload', '--doc', pcb, '--window', w], 900)
                P.open_doc_api(pcb, w)
                time.sleep(2)
                d = S.drc(w, pcb)
                cl = (d.get('counts') or {}).get('Clearance Error', 0)
                log('%s rebuild#%d DRC %s' % (b, k + 1,
                                              json.dumps(d.get('counts') or {}, ensure_ascii=False)))
                if cl == 0:
                    break
        else:
            P.save_ok(base)
            P.call(['doc', 'reload', '--doc', pcb, '--window', w], 900)
            P.open_doc_api(pcb, w)
            time.sleep(2)
            d = S.drc(w, pcb)
        d['at'] = time.strftime('%Y-%m-%d %H:%M')
        res = json.load(open(RES_NOW, encoding='utf-8')) if os.path.exists(RES_NOW) else {}
        res[b] = d
        json.dump(res, open(RES_NOW, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        log('%s DRC %s 信号残网 %d %s'
            % (b, json.dumps(d.get('counts') or {}, ensure_ascii=False),
               len(d.get('unconnected_sig') or []),
               ','.join(d.get('unconnected_sig') or [])[:120]))
    return 0


def main():
    a = sys.argv[1:]
    if not a or a[0] == 'list':
        r = residuals()
        log('残网板 %d 块 / %d 网' % (len(r), sum(len(v) for v in r.values())))
        for b in sorted(r, key=lambda x: -len(r[x])):
            print('  %-18s %2d  %s' % (b, len(r[b]), ', '.join(r[b])[:140]))
        return 0
    if a[0] == 'scan':
        boards = a[a.index('--boards') + 1].split(',') if '--boards' in a \
            else sorted(residuals())
        return do_scan([b.strip() for b in boards if b.strip()])
    if a[0] == 'route':
        tmax = int(a[a.index('--time') + 1]) if '--time' in a else 7200
        it = int(a[a.index('--iters') + 1]) if '--iters' in a else 4
        nets = [x for x in a[a.index('--nets') + 1].split(',')] if '--nets' in a \
            else None
        return do_route(a[1], tmax, it, '--tight' in a, nets,
                        '--from-scratch' in a)
    if a[0] == 'diff':
        return do_diff(a[1])
    if a[0] == 'verify':
        return do_verify(a[1])
    if a[0] == 'apply':
        return do_apply(a[1])
    if a[0] == 'check':
        return do_check(a[1], '--no-pour' not in a)
    print(__doc__)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
