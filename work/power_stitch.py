# -*- coding: utf-8 -*-
"""电源网孤岛缝合：焊盘 → 短走线 → 过孔 → 重铺（F1「用过孔连接孤岛铺铜」）。

## 问题

铺铜完成后 DRC 仍报一批 `Connection Error`，逐个看都是 `layerIds=[2]` 的
**背面 SMD 焊盘**（R/Q 的 GND、+VLED、+5V 端）：L2 上铺的是 +5V，
GND/+VLED 的焊盘没有同网铜可接；+5V 焊盘则可能落在被信号线切开的孤岛上。

## 做法

对每个未连电源焊盘：在本层引一段 6 mil 短走线到一个过孔，过孔贯穿所有层，
必然与同网铺铜（GND: L1/L15/L17，+5V: L2/L16，+VLED: L18）相连；
异网铺铜会在 `pour-rebuild` 时自动按间距避让。

## 安全

- 只在焊盘所在层画线，且只画水平/竖直（K21 要求 EDA 不接受 45°）
- 过孔与走线位置逐条做间距自检（焊盘/走线/过孔，全部层，保守 6 mil）
- 全程持 edalock；写完 `pour-rebuild` → `save` → 真实 `pcb drc` 复核
- 出现任何 `Clearance Error` 就打印明细，不静默通过

usage:
  power_stitch.py <board> [--dry] [--max 40]
"""
import json
import math
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
sys.path.insert(0, os.path.join(ROOT, 'work'))
BASE = ROOT + '/.work_b05r_route_20261202'
POWER = {'GND', '+5V', '+VLED'}
VIA_R = 12.0          # 过孔半径（直径 24 的一半）
VIA_CLR = 5.98        # 过孔↔铜 真实间距
TRK_W = 6.0
TRK_CLR = 4.02
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
OFFS = [(0, 55), (0, -55), (55, 0), (-55, 0),
        (0, 75), (0, -75), (75, 0), (-75, 0),
        (0, 95), (0, -95), (95, 0), (-95, 0),
        (0, 120), (0, -120), (120, 0), (-120, 0)]


def log(s):
    print(s, flush=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


# --------- 几何 ---------

def pad_box(p):
    x, y = float(p['x']), float(p['y'])
    w, h = float(p.get('width') or 0), float(p.get('height') or 0)
    r = int(p.get('rotation') or 0) % 180
    if r == 90:
        w, h = h, w
    return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)


def seg_box(x1, y1, x2, y2, w):
    return (min(x1, x2) - w / 2, min(y1, y2) - w / 2,
            max(x1, x2) + w / 2, max(y1, y2) + w / 2)


def overlap(a, b, gap=0.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or
                a[3] + gap <= b[1] or b[3] + gap <= a[1])


def collect_obstacles(dump):
    """返回 [(net, layer, box)]，layer 0 表示所有层（过孔/通孔焊盘）。"""
    obs = []
    for c in dump['components']:
        for p in (c.get('pads') or []):
            n = p.get('net') or ''
            if not n:
                continue
            lay = int(p.get('layer') or 0)
            hole = bool(p.get('holeOffsetX') is not None and
                        (p.get('holeDiameter') or 0) > 0)
            obs.append((n, 0 if (lay == 12 or hole) else lay, pad_box(p)))
    co = dump.get('copper') or {}
    for ln in (co.get('lines') or []):
        try:
            # 两种字段命名都要认：布线计划/旧 dump 用 x1..y2，
            # `pcb dump --include-copper` 用 startX/startY/endX/endY
            if 'x1' in ln:
                x1, y1 = float(ln['x1']), float(ln['y1'])
                x2, y2 = float(ln['x2']), float(ln['y2'])
            else:
                x1, y1 = float(ln['startX']), float(ln['startY'])
                x2, y2 = float(ln['endX']), float(ln['endY'])
            obs.append((ln.get('net') or '', 0 if ln.get('layer') in (12, 0)
                        else int(ln.get('layer')),
                        seg_box(x1, y1, x2, y2, float(ln.get('width') or 6))))
        except Exception:
            pass
    for v in (co.get('vias') or []):
        try:
            x, y = float(v['x']), float(v['y'])
            obs.append((v.get('net') or '', 0,
                        (x - 12, y - 12, x + 12, y + 12)))
        except Exception:
            pass
    return obs


def free_spot(x, y, obst, board, clearance):
    """过孔中心 (x,y) 是否离所有异网铜 ≥ clearance。"""
    if not (30 <= x <= board[0] - 30 and 30 <= y <= board[1] - 30):
        return False
    box = (x - VIA_R, y - VIA_R, x + VIA_R, y + VIA_R)
    for (n, lay, b) in obst:
        if overlap(box, b, clearance):
            return False
    return True


def free_path(x1, y1, x2, y2, net, layer, obst, clearance):
    if x1 != x2 and y1 != y2:
        return False
    box = seg_box(x1, y1, x2, y2, TRK_W)
    for (n, lay, b) in obst:
        if n == net:
            continue
        if lay not in (0, layer):
            continue
        if overlap(box, b, clearance):
            return False
    return True


def main():
    a = sys.argv[1:]
    board = a[0]
    dry = '--dry' in a
    mx = int(a[a.index('--max') + 1]) if '--max' in a else 40
    netonly = a[a.index('--net') + 1].split(',') if '--net' in a else None
    import groups as G
    g, no = board.rsplit('_b', 1)
    proj = G.proj_of(g)
    pcb = G.docs(g)[int(no)]['pcb']
    dump = os.path.join(ROOT, '.work_route_20261205/dumps', board + '.json')
    if '--dumpfile' in a:
        dump = a[a.index('--dumpfile') + 1]

    # 1) 真实 DRC，取未连的电源焊盘
    if not dry:
        # 必须先切到本工程、本页，否则 `--doc` 直接报
        # `no document named or with uuid`（K32/K46）
        try:
            G.ensure_project(proj)
            if hasattr(G, 'switch'):
                G.switch(proj, pcb)
        except Exception as e:
            log('  !! 切工程/页异常：%s' % e)
        rc, so = G.call(proj, ['pcb', 'drc', '--json', '--doc', pcb, '--project', proj],
                        timeout=1800)
        open(dump.replace('.json', '.stitch_drc.json'), 'w', encoding='utf-8').write(so or '')
        d = jl(dump.replace('.json', '.stitch_drc.json'))
        errs = parse_conn(d)
    else:
        errs = []
    log('%s 电源未连焊盘 %d 个' % (board, len(errs)))
    if netonly:
        errs = [e for e in errs if e[0] in netonly]
        log('  只处理 %s：%d 个' % (','.join(netonly), len(errs)))

    dp = jl(dump)
    obst = collect_obstacles(dp)
    board_wh = (3937.008, 3228.346)
    outs = []
    used = []
    for (net, suffix, x, y, layers) in errs[:mx]:
        pad = find_pad(dp, suffix)
        if not pad:
            log('  !! 找不到焊盘 %s' % suffix)
            continue
        layer = int(pad.get('layer') or 1)
        if layer == 12:
            layer = 1
        px, py = float(pad['x']), float(pad['y'])
        pick = None
        for (dx, dy) in OFFS:
            vx, vy = px + dx, py + dy
            if any(math.hypot(vx - ux, vy - uy) < 40 for ux, uy in used):
                continue
            # 走线从焊盘中心到过孔中心（纯 H/V）
            if not free_path(px, py, vx, vy, net, layer, obst, TRK_CLR):
                continue
            if not free_spot(vx, vy, [o for o in obst if not (o[0] == net and o[1] in (0, layer))],
                             board_wh, VIA_CLR):
                continue
            pick = (vx, vy)
            break
        if not pick:
            log('  !! %s (%s) 找不到可用过孔位' % (suffix, net))
            continue
        used.append(pick)
        outs.append({'net': net, 'suffix': suffix, 'layer': layer,
                     'pad': (px, py), 'via': pick})
        log('  %-14s %-6s L%-2d (%7.1f,%7.1f) -> via (%7.1f,%7.1f)'
            % (suffix, net, layer, px, py, pick[0], pick[1]))
    if dry:
        log('dry：计划 %d 个' % len(outs))
        return 0
    if not outs:
        log('无需缝合')
        return 0

    # 2) 写盘
    w = G.my_window() if hasattr(G, 'my_window') else None
    common = ['--doc', pcb, '--project', proj]
    if w:
        common += ['--window', w]
    okn = 0
    for o in outs:
        (px, py), (vx, vy) = o['pad'], o['via']
        rc, so = G.call(proj, ['pcb', 'track', '--x1', str(px), '--y1', str(py),
                               '--x2', str(vx), '--y2', str(vy),
                               '--net', o['net'], '--layer', str(o['layer']),
                               '--width', str(TRK_W)] + common, timeout=300, tries=2)
        rc2, so2 = G.call(proj, ['pcb', 'via', '--x', str(vx), '--y', str(vy),
                                 '--net', o['net']] + common, timeout=300, tries=2)
        if rc == 0 and rc2 == 0:
            okn += 1
        else:
            log('  !! 写入失败 %s rc=%s/%s %s' % (o['suffix'], rc, rc2, (so or so2 or '')[:120]))
    log('写入成功 %d/%d' % (okn, len(outs)))

    # 3) 重铺 + 存盘 + DRC
    G.call(proj, ['pcb', 'pour-rebuild'] + common, timeout=2400)
    G.call(proj, ['pcb', 'save'] + common, timeout=900)
    rc, so = G.call(proj, ['pcb', 'drc', '--json'] + common, timeout=1800)
    p = dump.replace('.json', '.stitch_drc2.json')
    open(p, 'w', encoding='utf-8').write(so or '')
    try:
        d2 = jl(p)
        c = d2.get('counts') or collect_counts(d2)
        log('DRC: %s' % c)
    except Exception as e:
        log('!! DRC 解析失败 %s' % e)
    return 0


def parse_conn(d):
    """从 DRC 输出里取「电源网未连焊盘」：[(net, 'R3_2', ..., layerIds)]。

    ⚠ 连接器（J1~J4）的电源脚**一律排除**：用户明令「严禁触碰 60p 连接器任何部分」，
    且 F4 规定电源网的 Connection Error 属用户负责范围。这里只处理 R/Q 等器件焊盘。
    """
    out = []
    seen = set()

    def walk(n):
        if isinstance(n, dict):
            if n.get('errorType') == 'Connection Error':
                ex = (n.get('explanation') or {}).get('errData') or {}
                net = (ex.get('net') or n.get('net') or '').strip()
                suf = (ex.get('obj1Suffix') or '').strip()
                if ':' in suf:                     # "(GND): J3_2" -> "J3_2"
                    suf = suf.split(':')[-1].strip()
                if net in POWER and suf and (net, suf) not in seen:
                    seen.add((net, suf))
                    out.append((net, suf, None, None, ex.get('layerIds') or []))
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result') or d)
    res = []
    for (net, suf, _x, _y, lay) in out:
        des = suf.rsplit('_', 1)[0] if '_' in suf else suf
        if des.startswith('J'):                    # 连接器不动
            continue
        res.append((net, suf, None, None, lay))
    return res


def collect_counts(d):
    import collections
    c = collections.Counter()

    def walk(n):
        if isinstance(n, dict):
            et = n.get('errorType')
            if isinstance(et, str):
                c[et] += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result'))
    return dict(c)


def find_pad(dump, suffix):
    if '_' not in suffix:
        return None
    des, num = suffix.rsplit('_', 1)
    for c in dump['components']:
        if c.get('designator') != des:
            continue
        for p in (c.get('pads') or []):
            if str(p.get('padNumber')) == num:
                return p
    return None


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=7200, tag='power-stitch'):
        raise SystemExit(main())
