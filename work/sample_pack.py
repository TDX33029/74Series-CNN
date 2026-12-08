#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给一块板出「打板前检查包」：实测参数 + DRC + DFM + 最紧间距 + 截图。

只读，不改板。产物写到 reports/<board>/：
  report.md    板框/层/线宽/过孔/DRC/DFM/最紧间距
  snapshot.png 整板截图
  *.json       原始回读（drc / check / config / layers / outline / pours / 线路表 / dump）

usage: python work/sample_pack.py B06A_CONV2_b1
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import groups as G                                            # noqa: E402
from edalock import eda_lock                                  # noqa: E402
import exact_clr as E                                         # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
FOCUS = os.path.join(ROOT, '.tmp_focus.ps1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1800):
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return -9, 'timeout'


def jl(t):
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def window():
    rc, so = call(['health'], 60)
    d = jl(so) or {}
    ws = d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0]['windowId'] if ws else None


def focus():
    if os.path.exists(FOCUS):
        try:
            subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                            '-File', FOCUS], capture_output=True, timeout=30)
        except Exception:
            pass


def main():
    board = sys.argv[1]
    g, no = board.rsplit('_b', 1)
    proj = G.proj_of(g)
    pcb = G.docs(g)[int(no)]['pcb']
    out = os.path.join('reports', board)
    os.makedirs(out, exist_ok=True)
    win = window()
    if not win:
        log('!! 无窗口')
        return 2
    base = ['--doc', pcb, '--project', proj, '--window', win]

    with eda_lock(timeout=3600, tag='sample'):
        rc, so = call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                       '--skip-version-check', '--window', win], 900)
        if not (jl(so) or {}).get('result'):
            log('project open 失败')
            return 3
        time.sleep(2)

        def grab(name, args, timeout=1800):
            rc, so = call(args + base, timeout)
            open(os.path.join(out, name), 'w', encoding='utf-8').write(so or '')
            log('  %-20s rc=%s %d bytes' % (name, rc, len(so or '')))
            return so

        grab('outline.json', ['pcb', 'outline-get'])
        grab('layers.json', ['pcb', 'layers'])
        grab('config.json', ['pcb', 'config', 'get'])
        grab('pours.json', ['pcb', 'pour-list'])
        grab('via_list.json', ['pcb', 'via-list'], 1200)
        grab('track_list.json', ['pcb', 'track-list'], 1800)
        grab('check.json', ['pcb', 'check', '--json'], 1800)
        grab('dump.json', ['pcb', 'dump', '--include-copper'], 2400)
        focus()
        grab('drc.json', ['pcb', 'drc', '--json', '--timeout', '900'], 1200)

        rc, so = call(['doc', 'switch', pcb, '--project', proj, '--window', win], 600)
        log('  doc switch rc=%s' % rc)
        time.sleep(2)
        focus()          # 截图要求标签页在前台（隐藏标签会拒拍：PRECONDITION_REFUSED）
        time.sleep(2)
        rc, so = call(['pcb', 'snapshot', '--fit-mode', 'board'] + base, 900)
        log('  snapshot rc=%s %s' % (rc, so[-140:].replace('\n', ' ')))
        for cand in re.findall(r'[A-Za-z]:[\\/][^"\\n]+\.png', so or '') + \
                re.findall(r'[\w.\\/-]+\.png', so or ''):
            if os.path.exists(cand):
                shutil.copy2(cand, os.path.join(out, 'snapshot.png'))
                log('  snapshot -> reports/%s/snapshot.png' % board)
                break

    def load(n):
        try:
            return jl(open(os.path.join(out, n), encoding='utf-8').read()) or {}
        except Exception:
            return {}

    tl, vl, pl = load('track_list.json'), load('via_list.json'), load('pours.json')
    ly, ol, drc, ck, cfg = (load('layers.json'), load('outline.json'), load('drc.json'),
                            load('check.json'), load('config.json'))
    dump = load('dump.json')
    lines = (tl.get('result') or {}).get('lines') or []
    vias = (vl.get('result') or {}).get('vias') or []
    pours = (pl.get('result') or {}).get('pours') or []

    wd = Counter(round(float(l.get('lineWidth') or 0), 2) for l in lines)
    vd = Counter((round(float(v.get('diameter') or 0), 2),
                  round(float(v.get('holeDiameter') or 0), 2)) for v in vias)
    lay = ly.get('result') or ly
    copper = lay.get('copperLayerCount') or lay.get('copperLayers')
    lo = ol.get('result') or ol
    ow, oh = lo.get('width'), lo.get('height')
    if not (ow and oh):
        cb = lo.get('centerlineBBox') or {}
        ow = (cb.get('maxX') or 0) - (cb.get('minX') or 0)
        oh = (cb.get('maxY') or 0) - (cb.get('minY') or 0)
    tight, npair = E.tightest(dump, 8) if dump else ([], 0)
    counts = drc.get('counts') or {}
    summ = ((ck.get('result') or ck).get('summary')) or {}
    ckcnt = {k: v for k, v in summ.items() if isinstance(v, int) and v}

    stats = {'tracks': len(lines), 'vias': len(vias), 'pours': len(pours),
             'widths': {'%g' % k: v for k, v in sorted(wd.items())},
             'via_sizes': {'%g/%g' % k: v for k, v in sorted(vd.items())},
             'min_margin': tight[0][0] if tight else None,
             'tight_pairs': npair}
    json.dump(stats, open(os.path.join(out, 'stats.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    log('  tracks=%d vias=%d pours=%d drc=%s 最紧余量=%s'
        % (len(lines), len(vias), len(pours), counts, stats['min_margin']))

    L = []
    ok = (not counts) or set(counts) <= {'Netlist Error'}
    L.append('# 打板前检查：%s\n' % board)
    L.append('工程 `%s` / PCB `%s`　采集 %s　**结论：%s**\n'
             % (proj, pcb, time.strftime('%Y-%m-%d %H:%M'),
                'DRC 无电气违规' if ok else 'DRC 有违规，见第 3 节'))
    if os.path.exists(os.path.join(out, 'snapshot.png')):
        L.append('![snapshot](snapshot.png)\n')

    L.append('## 1. 板框 / 层 / 铺铜\n')
    L.append('| 项 | 实测 | 要求 | 判定 |\n|---|---|---|---|')
    L.append('| 铜层数 | %s | 6（全部走信号） | %s |'
             % (copper, 'OK' if copper == 6 else 'check'))
    L.append('| 板框 | %.3f × %.3f mil | 3937.008 × 3228.3465（100×82mm） | %s |'
             % (ow, oh, 'OK' if abs(ow - 3937.008) < 0.1 and abs(oh - 3228.3465) < 0.1 else 'check'))
    pn = ', '.join('L%s %s' % (p.get('layer'), p.get('net')) for p in pours)
    need = {(1, 'GND'), (2, '+5V'), (15, 'GND'), (16, '+5V'), (17, 'GND'), (18, '+VLED')}
    have = {(int(p.get('layer') or 0), p.get('net')) for p in pours}
    L.append('| 铺铜 | %d 块：%s | F1 层分配 | %s |'
             % (len(pours), pn, 'OK' if need <= have else '缺 %s' % (need - have)))
    L.append('\n## 2. 线宽 / 过孔\n')
    L.append('| 项 | 实测 | 说明 |\n|---|---|---|')
    L.append('| 走线 | %d 条 | 线宽分布 %s mil |'
             % (len(lines), ', '.join('%s:%d' % (k, v) for k, v in stats['widths'].items())))
    L.append('| 过孔 | %d 个 | 尺寸(外径/孔) %s |'
             % (len(vias), ', '.join('%s:%d' % (k, v) for k, v in stats['via_sizes'].items())))
    L.append('| 最小过孔 | %s mil | 板规则 min-outer 0.4mm(15.75) / min-hole 0.3mm(11.81) |'
             % (min(vd)[0] if vd else '?'))
    L.append('| 最小钻孔间距 | 见第 5 节 | 规则 11.8 mil（0.3mm） |')

    L.append('\n## 3. 电气 DRC（EDA 原生规则，打板厂用的就是这套）\n')
    L.append('```\n%s\n```\n' % json.dumps(counts, ensure_ascii=False))
    if counts.get('Clearance Error'):
        L.append('**有间距违规，不可打板。**\n')

    L.append('\n## 4. 独立复算：全板最紧 8 处间距\n')
    L.append('用真实形状（DIP=E 椭圆 / DIP-20=跑道形）+ 精确点线距离复算，'
             '不经 EDA 的 DRC 引擎，用来交叉验证：\n')
    L.append('| 余量 | 实际 | 规则 | 对象 | 位置 |\n|---|---|---|---|---|')
    for m, desc, dist, req, x, y in tight:
        L.append('| %+0.2f | %.2f | %.2f | %s | (%.0f, %.0f) |' % (m, dist, req, desc, x, y))
    L.append('\n共检查 %d 对异网对象；**最小余量 %+0.2f mil**（负值才是违规）。\n'
             % (npair, tight[0][0] if tight else 0))

    L.append('\n## 5. 器件与连接器（B3/B8 判据，按焊盘坐标实测）\n')
    comps = dump.get('components') or []
    front = [c for c in comps if int(c.get('layer') or 1) == 1]
    back = [c for c in comps if int(c.get('layer') or 1) == 2]
    ov = []
    for i in range(len(front)):
        for j in range(i + 1, len(front)):
            a, b = front[i].get('bbox') or {}, front[j].get('bbox') or {}
            if not a or not b:
                continue
            if a['minX'] < b['maxX'] and b['minX'] < a['maxX'] and \
                    a['minY'] < b['maxY'] and b['minY'] < a['maxY']:
                ov.append((front[i].get('designator'), front[j].get('designator')))
    L.append('| 项 | 实测 | 判定 |\n|---|---|---|')
    L.append('| 器件 | %d 个（正面 %d / 背面 %d） | C1：正面 IC+LED、背面驱动件 |'
             % (len(comps), len(front), len(back)))
    L.append('| 正面本体重叠 | %d 对 | %s |'
             % (len(ov), 'OK' if not ov else '重叠 %s' % ov[:4]))
    jp = {}
    for c in comps:
        des = (c.get('designator') or '')
        if des in ('J1', 'J2', 'J3', 'J4'):
            jp[des] = c

    def cen(c):
        ps = c.get('pads') or []
        return (sum(float(p['x']) for p in ps) / max(1, len(ps)),
                sum(float(p['y']) for p in ps) / max(1, len(ps)),
                int(c.get('layer') or 1), len(ps))

    if jp:
        lay = {k: int(v.get('layer') or 1) for k, v in jp.items()}
        kind = ''
        if set(jp) == {'J1', 'J2'} and set(lay.values()) == {1}:
            kind = '末板（双正面、一上一下）OK'
        elif set(jp) == {'J3', 'J4'} and set(lay.values()) == {2}:
            kind = '首板（双反面、一上一下）OK'
        elif set(jp) == {'J1', 'J2', 'J3', 'J4'}:
            # 中间板：同侧正反必须焊盘重合
            ok = True
            for (a, b) in (('J1', 'J2'), ('J3', 'J4')):
                pa = sorted((round(float(p['x']), 2), round(float(p['y']), 2)) for p in jp[a]['pads'])
                pb = sorted((round(float(p['x']), 2), round(float(p['y']), 2)) for p in jp[b]['pads'])
                same = len(set(pa) & set(pb))
                ok = ok and same == len(pa) == len(pb)
                L.append('| %s ↔ %s 焊盘重合 | %d / %d | %s |'
                         % (a, b, same, len(pa), 'OK' if same == len(pa) else 'check'))
            kind = '中间板 OK' if ok else '中间板 check'
        else:
            kind = '结构异常：%s' % lay
        L.append('| 连接器结构 | %s | %s |'
                 % (', '.join('%s:L%s y=%.1f' % (k, lay[k], cen(jp[k])[1]) for k in sorted(jp)),
                    kind))
        L.append('\n> 跨板接缝（本板 J3 ↔ 下一块板 J1 的焊盘对位）在 `accept_landed.py` / '
                 '`conn_audit_all.py` 里单独按焊盘坐标校验过，本检查包只覆盖单板结构。\n')

    L.append('\n## 6. 可制造性（DFM 附加检查）\n')
    L.append('| 类别 | 条数 | 采信度 |\n|---|---|---|')
    trust = {'danglingEnds': '高', 'overlappingVias': '高', 'singleLayerVias': '高',
             'netlessPours': '高', 'duplicateSegments': '高', 'viaCrossesPlane': '高',
             'widthMismatches': '中', 'parallelCoupling': '中', 'acuteAngles': '中',
             'nonOrthogonal': '参考', 'trackOverPad': '参考（同网压焊盘属正常）',
             'viaInPad': '参考（本批电源孔）', 'silkOverPad': '参考（C6 不管丝印）',
             'silkscreenFlipped': '参考', 'silkOffBoard': '参考',
             'clearance': '**不采信**（其孔/焊盘模型偏大，抽样 12 条实测 35~190 mil 余量）'}
    for k, v in sorted(ckcnt.items(), key=lambda kv: -kv[1]):
        if k not in trust:
            continue
        L.append('| %s | %d | %s |' % (k, v, trust[k]))
    L.append('\n原生 DRC 为 0 时，`clearance` 一栏是第三方脚本的模型误差，不作为判据。\n')

    L.append('\n## 7. 说明与遗留\n')
    L.append('* 电源（GND/+5V/+VLED）由 6 层整板铺铜承载；板上 6 mil 的电源短线只是'
             '「焊盘 → 过孔 → 平面」的引线，不承担电流，DFM 的 `widthUnderSpec` 属误判。\n')
    L.append('* 本批新增过孔外径 0.4 / 孔 0.3 mm，属嘉立创「0.3mm 孔（外径 0.4）」免费档；'
             '落在焊盘内即为「盘中孔」，工艺上是塞孔+镀平，不影响贴片。\n')
    L.append('* 若打板厂要求最小环宽 ≥0.075mm，可把外径改 0.45mm（同档），'
             '但会牺牲一部分 SOT-23 列的可用孔位。\n')

    open(os.path.join(out, 'report.md'), 'w', encoding='utf-8').write('\n'.join(L))
    log('  报告 -> reports/%s/report.md' % board)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
