# -*- coding: utf-8 -*-
"""电源连通：把每个未连的电源焊盘（含 J1~J4 的电源脚）用「短线 + 过孔」接到同网铺铜。

## 背景

铺铜按层分配（L1 GND / L2 +5V / L15 GND / L16 +5V / L17 GND / L18 +VLED），所以：
* L2 上的 GND / +VLED 焊盘没有同层铜可接
* 连接器 J2/J3/J4 在 L2，其 GND 脚只能靠过孔下到 L1/L15/L17；
  L1 上的 +5V 脚只能下到 L2/L16；+VLED 全批只在 L18

每板约 40 个这样的脚 ⇒ 板子实际上拿不到电。
用户 2026-12-07 授权「电源可以通过任意方式处理，需要联通」。

## 做法（每板）

1. `pcb dump --include-copper` 取现场铜（不用磁盘 dump，避免过期）
2. `pcb drc --json` 取所有未连的电源焊盘（GND/+5V/+VLED）
3. **复用路由器掩膜**（router_v18.build_masks/build_ok）做 BFS：
   从焊盘中心沿本层可走格（真实间距模型）扩到最近的合法过孔位；
   固定候选（上下左右 80~200 mil）找不到时 BFS 一定能找到
4. **一次 plan-apply** 写入全部短线+过孔（比逐条 `pcb track/via` 快 40 倍）
5. `save` → `pour-rebuild` → `save` → `pcb drc`
6. 出现 Clearance Error：`rip-up --net GND,+5V,+VLED` 回滚 + 重铺 + 存盘，标 FAIL
7. 剩余未连不为 0 时再跑一轮（最多 `--rounds` 轮）

usage:
  power_vias.py <board> [...] [--dry] [--rounds 2] [--max 90] [--only-net GND,+5V]
"""
import json
import math
import os
import sys
from collections import deque

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
sys.path.insert(0, os.path.join(ROOT, '.work_b04r_route_20261202/scripts'))
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
# 缝合用的是 4 mil 栅格 + 加大余量：栅格化按格心标记，误差最大 STEP/2，
# 余量必须把这点吃进去，否则真实 DRC 会报 0.x mil（实测 13 处）。
os.environ.setdefault('ROUTE_STEP', '4')
os.environ.setdefault('ROUTE_PAD_INFLATE', '12')
os.environ.setdefault('ROUTE_TRACK_INFLATE', '13')
os.environ.setdefault('ROUTE_VIA_PAD_INFLATE', '21')
os.environ.setdefault('ROUTE_VIA_TRK_INFLATE', '24')
POWER = ('GND', '+5V', '+VLED')
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
LIDX = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
W, H = 3937.008, 3228.346
TRK_W = 6.0
VIA_R = 24.02 / 2.0
CLR_PAD = 5.98          # track/via <-> pad
CLR_VIA = 5.98          # via <-> via / via <-> track
CLR_TRK = 4.02          # track <-> track
EDGE = 24.8
OUTDIR = os.path.join(ROOT, '.work_route_20261205', 'power')
os.makedirs(OUTDIR, exist_ok=True)


def log(s):
    print(s, flush=True)


def jl(path):
    s = open(path, encoding='utf-8').read()
    i = min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


# ---------------------------------------------------------------- 几何工具

def box_of_pad(p):
    x, y = float(p['x']), float(p['y'])
    sh = p.get('shape') or []
    if len(sh) >= 3 and isinstance(sh[1], (int, float)):
        w, h = float(sh[1]), float(sh[2])
    else:
        w, h = float(p.get('width') or 0), float(p.get('height') or 0)
    if int(p.get('rotation') or 0) % 180 == 90:
        w, h = h, w
    return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)


def seg_box(x1, y1, x2, y2, w):
    return (min(x1, x2) - w / 2, min(y1, y2) - w / 2,
            max(x1, x2) + w / 2, max(y1, y2) + w / 2)


def hit(a, b, gap):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or
                a[3] + gap <= b[1] or b[3] + gap <= a[1])


def fix_slivers(dump):
    """`pcb dump` 会把椭圆通孔焊盘的 width 写成 mm（1.6）而 height 写成 mil（63），
    离线模型就把它当成 1.6 mil 细条 —— 走线会直接压过焊盘而自检看不见（K71/K82）。
    读入后按"圆盘"还原。"""
    n = 0
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            sh = p.get('shape') or []
            if len(sh) >= 3 and isinstance(sh[1], (int, float)) and \
                    isinstance(sh[2], (int, float)):
                lo, hi = min(float(sh[1]), float(sh[2])), max(float(sh[1]), float(sh[2]))
                if lo < 5 and hi >= 20:
                    sh[1] = sh[2] = hi
                    p['width'] = p['height'] = hi
                    n += 1
    return n


def collect(dump):
    """[(net, layer_or_0_all, kind, box)]；kind: pad/track/via"""
    obs = []
    for c in dump.get('components') or []:
        for p in (c.get('pads') or []):
            n = p.get('net') or ''
            # 无网焊盘（安装孔 / 测试点 / 定位孔）同样是物理障碍：
            # EDA 的 track↔hole 规则 = 6.93 mil，漏掉它们会写进去再被判 Clearance
            # （2026-12-07：B05A_b4 / B06A_b4 的 rollback 就是这一类）。
            if not n:
                n = '__NONET__'
            lay = int(p.get('layer') or 0)
            obs.append((n, 0 if lay == 12 else lay, 'pad', box_of_pad(p)))
    co = dump.get('copper') or {}
    for ln in (co.get('lines') or []):
        if 'x1' in ln:
            x1, y1, x2, y2 = (float(ln['x1']), float(ln['y1']),
                              float(ln['x2']), float(ln['y2']))
        else:
            x1, y1, x2, y2 = (float(ln['startX']), float(ln['startY']),
                              float(ln['endX']), float(ln['endY']))
        lay = int(ln.get('layer') or 1)
        obs.append((ln.get('net') or '', 0 if lay in (0, 12) else lay, 'track',
                    seg_box(x1, y1, x2, y2, float(ln.get('width') or TRK_W))))
    for v in (co.get('vias') or []):
        try:
            x, y = float(v['x']), float(v['y'])
            obs.append((v.get('net') or '', 0, 'via',
                        (x - VIA_R, y - VIA_R, x + VIA_R, y + VIA_R)))
        except Exception:
            pass
    return obs


def parse_drc(path):
    """未连的电源焊盘 [(net, designator_padnum)]，含连接器。"""
    d = jl(path)
    out, seen = [], set()

    def walk(n):
        if isinstance(n, dict):
            if n.get('errorType') == 'Connection Error':
                ex = (n.get('explanation') or {}).get('errData') or {}
                net = (ex.get('net') or n.get('net') or '').strip()
                suf = (ex.get('obj1Suffix') or '').strip()
                if ':' in suf:
                    suf = suf.split(':')[-1].strip()
                if net in POWER and '_' in suf and (net, suf) not in seen:
                    seen.add((net, suf))
                    out.append((net, suf))
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result') or d)
    return out


def drc_counts(path):
    d = jl(path)
    if isinstance(d.get('counts'), dict):
        return dict(d['counts'])
    import collections
    c = collections.Counter()

    def walk(n):
        if isinstance(n, dict):
            if isinstance(n.get('errorType'), str):
                c[n['errorType']] += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result'))
    return dict(c)


def find_pad(dump, suf):
    des, num = suf.rsplit('_', 1)
    for c in dump.get('components') or []:
        if c.get('designator') != des:
            continue
        for p in (c.get('pads') or []):
            if str(p.get('padNumber')) == num:
                return p
    return None


# ---------------------------------------------------------------- BFS 规划

def _replay_board(m, model, dump):
    """把板上已有铜（走线/过孔）写进掩膜。

    `router_v18.build_masks()` 只标焊盘 —— 路由器自己的铜是 `rebuild()` 里
    逐个 replay 的。我们不是路由器，必须自己把 dump 里的铜灌进去，否则
    缝出来的短线会直接穿过信号线（实测 13 处 0.0~0.5 mil）。
    """
    import router_v18 as R
    co = dump.get('copper') or {}
    n = 0
    for ln in (co.get('lines') or []):
        try:
            if 'x1' in ln:
                x1, y1, x2, y2 = (float(ln['x1']), float(ln['y1']),
                                  float(ln['x2']), float(ln['y2']))
            else:
                x1, y1, x2, y2 = (float(ln['startX']), float(ln['startY']),
                                  float(ln['endX']), float(ln['endY']))
            lay = int(ln.get('layer') or 1)
            li = R.LIDX.get(lay)
            if li is None:
                continue
            nid = model.net_id.get(ln.get('net') or '', -99)
            R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2,
                         R.TRACK_INFLATE, nid)
            R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                         R.VIA_TRK_INFLATE, nid)
            n += 1
        except Exception:
            pass
    for v in (co.get('vias') or []):
        try:
            R.mark_via(m, float(v['x']), float(v['y']),
                       model.net_id.get(v.get('net') or '', -99))
            n += 1
        except Exception:
            pass
    return n


def _stitch_violations(st, obst, extra=None):
    """精确复算一段缝合（短线+过孔）与异网对象的间距。

    `STITCH_EXTRA`（环境变量，默认 0.5）是自检余量：实测 EDA 还会查 track↔hole
    （6.93 mil）等在 `collect()` 里没有单独建模的对象，rollback 过的板重跑时
    把余量放大到 2.0 能显著降低"写进去又被 DRC 判违规"的概率。
    """
    if extra is None:
        extra = float(os.environ.get('STITCH_EXTRA', '0.5'))
    PLAN2EDA = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    bad = []
    for ln in st['lines']:
        eda = PLAN2EDA[ln['Layer']]
        sb = seg_box(ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], TRK_W)
        for (n, lay, kind, b) in obst:
            if n == st['net']:
                continue
            if lay not in (0, eda):
                continue
            need = CLR_TRK if kind == 'track' else CLR_PAD
            if hit(sb, b, need + extra):
                bad.append(('track', eda, kind, n))
    for (vx, vy) in st['vias']:
        vb = (vx - VIA_R, vy - VIA_R, vx + VIA_R, vy + VIA_R)
        for (n, lay, kind, b) in obst:
            if n == st['net']:
                continue
            if hit(vb, b, CLR_VIA + extra):
                bad.append(('via', None, kind, n))
    return bad


def _build_stitch(pad, net, li, site, par, sx, sy, R):
    """由 BFS 父指针生成「焊盘中心 → 过孔」的 H/V 折线（已合并共线段）。"""
    path = [site]
    while path[-1] in par:
        path.append(par[path[-1]])
    if path[-1] != (sx, sy):
        path.append((sx, sy))
    path.reverse()
    pts = [(x * R.STEP, y * R.STEP) for (x, y) in path]
    pts[0] = (float(pad['x']), float(pad['y']))
    simp = [pts[0]]
    for k in range(1, len(pts)):
        if k == len(pts) - 1:
            simp.append(pts[k])
            break
        ax, ay = simp[-1]
        bx, by = pts[k]
        cx, cy = pts[k + 1]
        if (abs(bx - ax) < 1e-6 and abs(cx - bx) < 1e-6) or \
           (abs(by - ay) < 1e-6 and abs(cy - by) < 1e-6):
            continue
        simp.append(pts[k])
    lines = []
    for k in range(len(simp) - 1):
        x1, y1 = simp[k]
        x2, y2 = simp[k + 1]
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            continue
        lines.append({'Layer': li, 'X1': round(x1, 3), 'Y1': round(y1, 3),
                      'X2': round(x2, 3), 'Y2': round(y2, 3)})
    if not lines:
        return None
    return {'net': net, 'suf': None, 'lines': lines,
            'vias': [[round(site[0] * R.STEP, 3), round(site[1] * R.STEP, 3)]]}


def _build_path(pad, li, site, par, sx, sy, R, end_xy=None):
    """BFS 父指针 → H/V 折线（不生成过孔，用于「焊盘到焊盘」连接）。"""
    path = [site]
    while path[-1] in par:
        path.append(par[path[-1]])
    if path[-1] != (sx, sy):
        path.append((sx, sy))
    path.reverse()
    pts = [(x * R.STEP, y * R.STEP) for (x, y) in path]
    pts[0] = (float(pad['x']), float(pad['y']))
    if end_xy:
        pts[-1] = (float(end_xy[0]), float(end_xy[1]))
    simp = [pts[0]]
    for k in range(1, len(pts)):
        if k == len(pts) - 1:
            simp.append(pts[k])
            break
        ax, ay = simp[-1]
        bx, by = pts[k]
        cx, cy = pts[k + 1]
        if (abs(bx - ax) < 1e-6 and abs(cx - bx) < 1e-6) or \
           (abs(by - ay) < 1e-6 and abs(cy - by) < 1e-6):
            continue
        simp.append(pts[k])
    lines = []
    for k in range(len(simp) - 1):
        x1, y1 = simp[k]
        x2, y2 = simp[k + 1]
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            continue
        lines.append({'Layer': li, 'X1': round(x1, 3), 'Y1': round(y1, 3),
                      'X2': round(x2, 3), 'Y2': round(y2, 3)})
    return lines or None


def plan_links(dump_path, missed, anchors, radius_mil=520, block_vias=()):
    """给「找不到合法过孔位」的电源焊盘找第二条路：同层走线接到**同网已连通焊盘**。

    锚点 = 通孔电源焊盘（本身就接平面）+ 本轮已缝好的焊盘（`anchors`，形如
    `'Q705_2'`）。接上之后该焊盘也变成锚点，逐颗扩散，等效于沿驱动管一列拉一根
    GND 母线，只在最上面一颗打一个过孔。
    """
    import router_v18 as R

    dump = jl(dump_path)
    model = R.Model(dump_path)
    m = R.build_masks(model)
    _replay_board(m, model, dump)
    for (bx, by) in block_vias:
        try:
            R.mark_via(m, bx, by, 0)
        except Exception:
            pass
    obst = collect(dump)
    plans = {n: {'net': n, 'width': TRK_W, 'lines': [], 'vias': []} for n in POWER}
    linked = set(anchors)
    # 通孔电源焊盘天生接平面
    for p in model.pads:
        if (p.get('net') or '') in POWER and p.get('layer') == 12:
            linked.add('%s_%s' % (p['des'], p['pad']))
    done, miss = [], []
    rad = int(radius_mil / R.STEP)
    for suf in missed:
        if suf in linked:
            continue
        ds, pn = suf.rsplit('_', 1)
        cand = [q for q in model.pads if q.get('des') == ds and str(q.get('pad')) == pn]
        if not cand:
            miss.append(suf)
            continue
        pad = cand[0]
        net = pad.get('net') or ''
        if net not in POWER:
            miss.append(suf)
            continue
        li = R.LIDX[1] if pad['layer'] in (12, 1) else R.LIDX[2]
        tg = [q for q in model.pads
              if (q.get('net') or '') == net and '%s_%s' % (q['des'], q['pad']) in linked
              and (q['layer'] == 12 or pad['layer'] == 12 or q['layer'] == pad['layer'])]
        if not tg:
            miss.append(suf)
            continue
        ok, _vok = R.build_ok(m, model.net_id[net])
        sx = int(round(pad['x'] / R.STEP))
        sy = int(round(pad['y'] / R.STEP))
        if not (0 <= sx < R.NX and 0 <= sy < R.NY):
            miss.append(suf)
            continue
        seen = set()
        par = {}
        q = deque()
        if ok[li, sy, sx]:
            seen.add((sx, sy))
            q.append((sx, sy))
        else:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = sx + dx, sy + dy
                if 0 <= nx < R.NX and 0 <= ny < R.NY and ok[li, ny, nx]:
                    seen.add((nx, ny))
                    par[(nx, ny)] = (sx, sy)
                    q.append((nx, ny))
        hit = None
        while q:
            x, y = q.popleft()
            if abs(x - sx) + abs(y - sy) > rad:
                continue
            px, py = x * R.STEP, y * R.STEP
            for t in tg:
                if abs(px - float(t['x'])) <= 45 and abs(py - float(t['y'])) <= 45:
                    hit = (x, y, t)
                    break
            if hit:
                break
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < R.NX and 0 <= ny < R.NY):
                    continue
                if (nx, ny) in seen or not ok[li, ny, nx]:
                    continue
                seen.add((nx, ny))
                par[(nx, ny)] = (x, y)
                q.append((nx, ny))
        if not hit:
            miss.append(suf)
            continue
        x, y, t = hit
        lines = _build_path(pad, li, (x, y), par, sx, sy, R,
                            end_xy=(float(t['x']), float(t['y'])))
        if not lines:
            miss.append(suf)
            continue
        st = {'net': net, 'lines': lines, 'vias': []}
        if _stitch_violations(st, obst):
            miss.append(suf)
            continue
        plans[net]['lines'].extend(lines)
        for ln in lines:
            R.raster_seg(m['trk'][li], m['trk_net'][li], ln['X1'], ln['Y1'],
                         ln['X2'], ln['Y2'], R.TRACK_INFLATE, model.net_id[net])
            R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], ln['X1'], ln['Y1'],
                         ln['X2'], ln['Y2'], R.VIA_TRK_INFLATE, model.net_id[net])
        linked.add(suf)
        done.append((net, suf, 'link->' + '%s_%s' % (t['des'], t['pad'])))
    return [plans[n] for n in POWER if plans[n]['lines'] or plans[n]['vias']], done, miss


def existing_power(dump):
    """从 dump 里取已在板上的电源铜（plan-apply 是「整网替换」语义，
    每轮计划必须包含已有的电源走线/过孔，否则会被删掉）。"""
    EDA2PLAN = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
    out = {n: {'net': n, 'width': TRK_W, 'lines': [], 'vias': []} for n in POWER}
    co = dump.get('copper') or {}
    for ln in (co.get('lines') or []):
        net = ln.get('net') or ''
        if net not in out:
            continue
        li = EDA2PLAN.get(int(ln.get('layer') or 0))
        if li is None:
            continue
        if 'x1' in ln:
            x1, y1, x2, y2 = ln['x1'], ln['y1'], ln['x2'], ln['y2']
        else:
            x1, y1, x2, y2 = ln['startX'], ln['startY'], ln['endX'], ln['endY']
        out[net]['lines'].append({'Layer': li, 'X1': round(float(x1), 3),
                                  'Y1': round(float(y1), 3), 'X2': round(float(x2), 3),
                                  'Y2': round(float(y2), 3)})
    for v in (co.get('vias') or []):
        net = v.get('net') or ''
        if net not in out:
            continue
        out[net]['vias'].append([round(float(v['x']), 3), round(float(v['y']), 3)])
    return out


def isolated_vias(path):
    """DRC 里「孤立过孔」（Via 未连）的坐标（mil）。位置单位是 10 mil（K54）。"""
    d = jl(path)
    out = set()

    def walk(n):
        if isinstance(n, dict):
            if n.get('errorType') == 'Connection Error':
                ex = (n.get('explanation') or {}).get('errData') or {}
                if ex.get('obj1Type') == 'Via' and isinstance(ex.get('position'), dict):
                    out.add((round(float(ex['position']['x']) * 10, 1),
                             round(float(ex['position']['y']) * 10, 1)))
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result') or d)
    return out


def plan_bfs(dump_path, targets, radius_mil=260, block_vias=()):
    """用路由器掩膜找最近合法过孔位；返回 (plan, done, miss, dropped)。"""
    import router_v18 as R

    dump = jl(dump_path)
    model = R.Model(dump_path)
    m = R.build_masks(model)
    ncu = _replay_board(m, model, dump)
    for (bx, by) in block_vias:
        try:
            R.mark_via(m, bx, by, 0)
        except Exception:
            pass
    obst = collect(dump)
    bynet = {}
    dirty = {}
    for net in POWER:
        if net in model.net_id:
            bynet[net] = list(R.build_ok(m, model.net_id[net]))
            dirty[net] = False
    plans = {n: {'net': n, 'width': TRK_W, 'lines': [], 'vias': []} for n in POWER}
    done, miss, dropped = [], [], []
    rad = int(radius_mil / R.STEP)
    for (net, suf) in targets:
        cand = [q for q in model.pads
                if q.get('des') == suf.rsplit('_', 1)[0]
                and str(q.get('pad')) == suf.rsplit('_', 1)[1]]
        if not cand or net not in bynet:
            miss.append(suf)
            continue
        pad = cand[0]
        # 关键：每颗缝完都要让**所有**电源网重算 mask。旧写法只刷新刚缝的那个网，
        # 于是 +VLED 随后落在 +5V 新加的铜上（2026-12-07 B06A_b4 的 9 处 Track↔Track 0.2）。
        if dirty.get(net, True):
            bynet[net] = list(R.build_ok(m, model.net_id[net]))
            dirty[net] = False
        ok, vok = bynet[net]
        li = R.LIDX[1] if pad['layer'] in (12, 1) else R.LIDX[2]
        sx = int(round(pad['x'] / R.STEP))
        sy = int(round(pad['y'] / R.STEP))
        if not (0 <= sx < R.NX and 0 <= sy < R.NY):
            miss.append(suf)
            continue
        seen = set()
        par = {}
        q = deque()
        if ok[li, sy, sx]:
            seen.add((sx, sy))
            q.append((sx, sy))
        else:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = sx + dx, sy + dy
                if 0 <= nx < R.NX and 0 <= ny < R.NY and ok[li, ny, nx]:
                    seen.add((nx, ny))
                    par[(nx, ny)] = (sx, sy)
                    q.append((nx, ny))
        site = None
        st = None
        while q:
            x, y = q.popleft()
            if abs(x - sx) + abs(y - sy) > rad:
                continue
            if vok[y, x]:
                cand = _build_stitch(pad, net, li, (x, y), par, sx, sy, R)
                if cand is not None and not _stitch_violations(cand, obst):
                    site = (x, y)
                    st = cand
                    break
                # 位置合法但精确复算不过（栅格余量不足/贴边），继续找更远的
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < R.NX and 0 <= ny < R.NY):
                    continue
                if (nx, ny) in seen or not ok[li, ny, nx]:
                    continue
                seen.add((nx, ny))
                par[(nx, ny)] = (x, y)
                q.append((nx, ny))
        if site is None:
            miss.append(suf)
            continue
        lines = st['lines']
        plans[net]['lines'].extend(lines)
        plans[net]['vias'].extend(st['vias'])
        done.append((net, suf, tuple(st['vias'][0])))
        # 更新掩膜，后续焊盘避开这次新增的过孔/走线
        R.mark_via(m, st['vias'][0][0], st['vias'][0][1], model.net_id[net])
        for ln in lines:
            R.raster_seg(m['trk'][li], m['trk_net'][li], ln['X1'], ln['Y1'],
                         ln['X2'], ln['Y2'], R.TRACK_INFLATE, model.net_id[net])
            R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], ln['X1'], ln['Y1'],
                         ln['X2'], ln['Y2'], R.VIA_TRK_INFLATE, model.net_id[net])
        for n in POWER:
            dirty[n] = True
    log('    [mask] 板铜 replay %d 个对象' % ncu)
    return [plans[n] for n in POWER if plans[n]['lines'] or plans[n]['vias']], done, miss, dropped


# ---------------------------------------------------------------- 主流程

def main():
    argv = sys.argv[1:]
    dry = '--dry' in argv
    rounds = int(argv[argv.index('--rounds') + 1]) if '--rounds' in argv else 2
    nmax = int(argv[argv.index('--max') + 1]) if '--max' in argv else 90
    rad0 = int(argv[argv.index('--radius') + 1]) if '--radius' in argv else 520
    onlynet = None
    if '--only-net' in argv:
        onlynet = set(argv[argv.index('--only-net') + 1].split(','))
    boards = [a for a in argv if not a.startswith('--') and not a.replace(',', '').isdigit()]
    import groups as G

    rep = []
    for b in boards:
        g, no = b.rsplit('_b', 1)
        proj = G.proj_of(g)
        pcb = G.docs(g)[int(no)]['pcb']
        bdir = os.path.join(OUTDIR, b)
        os.makedirs(bdir, exist_ok=True)
        row = {'board': b}
        try:
            G.ensure_project(proj)
            G.switch(proj, pcb)
            if '--clean-power' in argv:
                # 用于被半成品电源铜污染的板（例如 2026-12-07 15:56 那次中断：
                # 78 段 GND 写进去没做 pour/DRC，与 +VLED 有 170 处冲突）。
                log('%s 先清空电源网铜（GND/+5V/+VLED）' % b)
                G.call(proj, ['pcb', 'rip-up', '--net', 'GND,+5V,+VLED',
                              '--doc', pcb], timeout=900)
                G.call(proj, ['pcb', 'save', '--doc', pcb], timeout=900)
                G.call(proj, ['pcb', 'pour-rebuild', '--doc', pcb], timeout=2400)
                G.call(proj, ['pcb', 'save', '--doc', pcb], timeout=900)
            written = 0
            bad_vias = set()
            for rnd in range(rounds):
                dp = os.path.join(bdir, 'dump_%d.json' % rnd)
                rc, so = G.call(proj, ['pcb', 'dump', '--include-copper', '--doc', pcb],
                                timeout=2400)
                if rc != 0 or '{' not in (so or ''):
                    row['error'] = 'dump rc=%s' % rc
                    break
                open(dp, 'w', encoding='utf-8').write(so)
                # dump 尾部会跟 ⚠ staleRisk 等提示行；router_v18.Model 内部是
                # json.load（不认尾随文本），所以另存一份纯净 JSON 给它用。
                dc = os.path.join(bdir, 'dump_clean_%d.json' % rnd)
                try:
                    _dd = jl(dp)
                    _ns = fix_slivers(_dd)
                    if _ns:
                        log('%s r%d 修正滑条焊盘 %d 个（K71）' % (b, rnd, _ns))
                    json.dump(_dd, open(dc, 'w', encoding='utf-8'),
                              ensure_ascii=False)
                except Exception as e:
                    row['error'] = 'dump parse: %s' % e
                    break
                drc0 = os.path.join(bdir, 'drc_before_%d.json' % rnd)
                rc, so = G.call(proj, ['pcb', 'drc', '--json', '--doc', pcb], timeout=2400)
                open(drc0, 'w', encoding='utf-8').write(so or '')
                if '{' not in (so or ''):
                    row['error'] = 'drc no-json rc=%s' % rc
                    break
                targets = parse_drc(drc0)
                if onlynet:
                    targets = [t for t in targets if t[0] in onlynet]
                log('%s r%d 未连电源脚 %d' % (b, rnd, len(targets)))
                if not targets:
                    row['left'] = 0
                    break
                targets = targets[:nmax]
                plan, done, miss, dropped = plan_bfs(dc, targets,
                                                    radius_mil=rad0 * (2 ** rnd),
                                                    block_vias=bad_vias)
                if dropped:
                    log('%s r%d 自检丢弃 %d: %s' % (b, rnd, len(dropped), dropped[:3]))
                log('%s r%d 可缝合 %d，无位 %d %s' % (b, rnd, len(done), len(miss), miss[:6]))
                # 第二阶段：找不到过孔位的焊盘，改走「焊盘到同网已连通焊盘」的短线
                if miss:
                    anchors = set(s for (_n, s, _v) in done)
                    lp, ld, lm = plan_links(dc, miss, anchors,
                                            radius_mil=rad0 * (2 ** rnd),
                                            block_vias=bad_vias)
                    if ld:
                        byn = {e['net']: e for e in plan}
                        for e in lp:
                            tgt = byn.get(e['net'])
                            if tgt is not None:
                                tgt['lines'].extend(e['lines'])
                            else:
                                plan.append(e)
                                byn[e['net']] = e
                        log('%s r%d 焊盘-焊盘 再连 %d，剩无位 %d'
                            % (b, rnd, len(ld), len(lm)))
                        done = done + ld
                        miss = lm
                if not done:
                    row['error'] = 'no spot'
                    row['left'] = len(targets)
                    break
                # 合并板上已有的电源铜（plan-apply 整网替换，不合并会丢上一轮成果）
                ex = existing_power(jl(dp))
                merged = []
                for e in plan:
                    base = ex.get(e['net']) or {'lines': [], 'vias': []}
                    # 上一轮被 DRC 判为「孤立过孔」的位置不再保留（换点位重试）
                    base_v = [v for v in base['vias']
                              if not any(abs(v[0] - bx) < 1.5 and abs(v[1] - by) < 1.5
                                         for (bx, by) in bad_vias)]
                    base_l = [ln for ln in base['lines']
                              if not any((abs(ln['X2'] - bx) < 1.5 and abs(ln['Y2'] - by) < 1.5)
                                         or (abs(ln['X1'] - bx) < 1.5 and abs(ln['Y1'] - by) < 1.5)
                                         for (bx, by) in bad_vias)]
                    vias = [[v[0], v[1]] for v in base_v] + \
                           [v for v in e['vias'] if tuple(v) not in
                            {tuple(x) for x in base_v}]
                    lines = base_l + e['lines']
                    merged.append({'net': e['net'], 'width': TRK_W,
                                   'lines': lines, 'vias': vias})
                # 已有铜里还有的网（本轮没缝）也要带上，否则被整网替换删掉
                for n in POWER:
                    if any(m['net'] == n for m in merged):
                        continue
                    base = ex.get(n) or {'lines': [], 'vias': []}
                    if base['lines'] or base['vias']:
                        merged.append({'net': n, 'width': TRK_W,
                                       'lines': base['lines'], 'vias': base['vias']})
                plan = merged
                pp = os.path.join(bdir, 'plan_power_r%d.json' % rnd)
                json.dump(plan, open(pp, 'w', encoding='utf-8'), ensure_ascii=False)
                if dry:
                    row['dry_plan'] = len(done)
                    break
                rc, so = G.call(proj, ['pcb', 'plan-apply', '--plan', pp,
                                       '--project-uuid', proj, '--layer-map', LAP,
                                       '--doc', pcb], timeout=1800, tries=2)
                open(os.path.join(bdir, 'apply_r%d.txt' % rnd), 'w',
                     encoding='utf-8').write(so or '')
                if rc != 0:
                    # 与 apply_plan.py 同口径：只报 length 对账差异（引擎侧长度归一）
                    # 且 otherNetsIntact、确实写了线 ⇒ 铜已落地，继续 save/pour/DRC。
                    tol = False
                    try:
                        i0 = so.find('{')
                        a = json.JSONDecoder().raw_decode(so[i0:])[0]
                        mm = a.get('mismatches') or []
                        tol = bool(mm) and a.get('otherNetsIntact') and \
                            all(m.get('kind') == 'length' for m in mm) and \
                            (a.get('linesCreated') or 0) > 0
                        if tol:
                            log('%s r%d 仅长度对账差异 %d 处，铜已写入，继续'
                                % (b, rnd, len(mm)))
                    except Exception:
                        tol = False
                    if not tol:
                        row['error'] = 'plan-apply rc=%s' % rc
                        break
                written += len(done)
                G.call(proj, ['pcb', 'save', '--doc', pcb], timeout=900)
                G.call(proj, ['pcb', 'pour-rebuild', '--doc', pcb], timeout=2400)
                G.call(proj, ['pcb', 'save', '--doc', pcb], timeout=900)
                drc1 = os.path.join(bdir, 'drc_after_%d.json' % rnd)
                rc, so = G.call(proj, ['pcb', 'drc', '--json', '--doc', pcb], timeout=2400)
                open(drc1, 'w', encoding='utf-8').write(so or '')
                if '{' not in (so or ''):
                    row['error'] = 'drc after no-json rc=%s' % rc
                    break
                c = drc_counts(drc1)
                log('%s r%d DRC %s' % (b, rnd, c))
                iso = isolated_vias(drc1)
                if iso:
                    bad_vias |= iso
                    log('%s r%d 孤立过孔 %d 个，下一轮换点位' % (b, rnd, len(iso)))
                if c.get('Clearance Error', 0):
                    log('%s !! Clearance %d -> 回滚电源铜' % (b, c['Clearance Error']))
                    G.call(proj, ['pcb', 'rip-up', '--net', 'GND,+5V,+VLED', '--doc', pcb],
                           timeout=900)
                    G.call(proj, ['pcb', 'pour-rebuild', '--doc', pcb], timeout=2400)
                    G.call(proj, ['pcb', 'save', '--doc', pcb], timeout=900)
                    row['error'] = 'clearance %d' % c['Clearance Error']
                    break
                left = parse_drc(drc1)
                if onlynet:
                    left = [t for t in left if t[0] in onlynet]
                row['left'] = len(left)
                log('%s r%d 剩余未连电源脚 %d' % (b, rnd, len(left)))
                if not left:
                    break
            row['written'] = written
            row.setdefault('left', None)
        except Exception as e:
            row['error'] = '%s: %s' % (type(e).__name__, e)
        rep.append(row)
        log('  -> %s' % row)
        # 合并写回：power_all 用 report.json 判断"哪些板已完成"，如果这里只写本批
        # 的几块，前面批次的结果会被覆盖，队列就会重复跑已完成/已排队的板。
        allrep = {}
        _rp = os.path.join(OUTDIR, 'report.json')
        if os.path.exists(_rp):
            try:
                for r in json.load(open(_rp, encoding='utf-8')):
                    allrep[r.get('board')] = r
            except Exception:
                allrep = {}
        for r in rep:
            allrep[r.get('board')] = r
        json.dump(list(allrep.values()), open(_rp, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    log('\n汇总')
    for r in rep:
        log('  %-18s %s' % (r['board'], {k: v for k, v in r.items() if k != 'board'}))
    return 0


def _heartbeat_loop():
    """长跑必须持续刷新锁时间戳：edalock 在 4*STALE 未刷新时会判定陈旧并让
    别的进程抢锁（2026-12-07 实测：power_vias 持锁 68 分钟后被 b2 写板器抢走，
    两边同时写 EDA ⇒ ACTION_BUSY 死锁）。"""
    import threading
    import time as _t
    from edalock import heartbeat

    def loop():
        while True:
            _t.sleep(45)
            heartbeat()

    th = threading.Thread(target=loop, daemon=True)
    th.start()


if __name__ == '__main__':
    from edalock import eda_lock
    with eda_lock(timeout=14400, tag='power-vias'):
        _heartbeat_loop()
        raise SystemExit(main())
