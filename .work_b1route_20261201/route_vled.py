#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""+VLED 主干布线（确定性，不用 A*）。

几何事实（现场实测）：
  * 14 个 +VLED SMD 焊盘全在 x≈3252.6 竖列，y = 183, 333, 483, 633, 783, 950,
    1303, 1453, 1603, 1903, 2053, 2203, 2353, 2503
  * 同一竖列上交替排列着各 R 的信号脚（y 在 VLED 脚之间），无法直连
  * x = 3340..3465 有一条 183..2503 完全空闲的竖直走廊（实测 2324 mil 无阻挡）
  * J1 的 +VLED 是 pin9(155,464.2) / pin10(55,464.2)，TH 焊盘

策略：
  J1.9/10 → 横穿到 x=3400 走廊 → 竖直贯穿全高
  每个 R 的 VLED 脚 → 水平引到 x=3400 走廊
  全部走 L2（SMD 只能 L2）；J1 是 TH，可在任意层接入
"""
import json, io, sys, math
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
import router2 as RR

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
b = RR.Board(A + r'\b1_model.json')
pad_infl, th_own, body = RR.build_static(b, False)
R = RR.Router(b, pad_infl, th_own, body)
nid = b.net_id['+VLED']

# 载入既有信号网铜（v8 是完整可用的 141 网计划）
plan = json.load(io.open(A + r'\b1_plan_v8.json', encoding='utf-8'))
for e in plan:
    if e.get('failed'):
        continue
    eid = b.net_id.get(e['net'])
    if eid is None:
        continue
    for l in e['lines']:
        li = RR.LIDX.get(l['Layer'])
        if li is None:
            continue
        RR.stamp_seg(R.trk, li, l['X1'], l['Y1'], l['X2'], l['Y2'], RR.TRK_INFL, True)
        bb = RR._bbox_cells(min(l['X1'], l['X2']) - RR.TRK_INFL, max(l['X1'], l['X2']) + RR.TRK_INFL,
                            min(l['Y1'], l['Y2']) - RR.TRK_INFL, max(l['Y1'], l['Y2']) + RR.TRK_INFL)
        if bb:
            ix0, ix1, iy0, iy1 = bb
            dd = RR.seg_dist_grid(l['X1'], l['Y1'], l['X2'], l['Y2'], ix0, ix1, iy0, iy1)
            R.trk_net[li, iy0:iy1 + 1, ix0:ix1 + 1][dd <= RR.TRK_INFL] = eid
    for v in e['vias']:
        i_, j_ = int(round(v[1] / RR.STEP)), int(round(v[0] / RR.STEP))
        R.via_use[i_, j_] = True
        R.via_net[i_, j_] = eid
        R.stamp_via_block(eid, i_, j_)

L2 = RR.LIDX[2]
TRUNK_X = 3400.0

vl_pads = b.nets['+VLED']
smd = [p for p in vl_pads if p['layer'] != 12]
ths = [p for p in vl_pads if p['layer'] == 12]
print('VLED smd=%d th=%d' % (len(smd), len(ths)), flush=True)

ok = R.ok_mask(nid)
segs_out = []


def emit(x1, y1, x2, y2, tag):
    """检查并写一段 L2 走线（只允许 H/V/45°）。"""
    dx, dy = abs(x2 - x1), abs(y2 - y1)
    if not (dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-6):
        print('  skip non-HV45', tag)
        return False
    if not RR.seg_ok(ok, L2, x1, y1, x2, y2):
        print('  BLOCKED', tag, (x1, y1, x2, y2))
        return False
    segs_out.append(dict(Layer=2, X1=round(x1, 3), Y1=round(y1, 3),
                         X2=round(x2, 3), Y2=round(y2, 3)))
    RR.stamp_seg(R.trk, L2, x1, y1, x2, y2, RR.TRK_INFL, True)
    bb = RR._bbox_cells(min(x1, x2) - RR.TRK_INFL, max(x1, x2) + RR.TRK_INFL,
                        min(y1, y2) - RR.TRK_INFL, max(y1, y2) + RR.TRK_INFL)
    if bb:
        ix0, ix1, iy0, iy1 = bb
        dd = RR.seg_dist_grid(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
        R.trk_net[L2, iy0:iy1 + 1, ix0:ix1 + 1][dd <= RR.TRK_INFL] = nid
    return True


# 1) 主干竖线：从最低到最高 VLED 脚
all_y = sorted(p['y'] for p in smd)
y_lo, y_hi = all_y[0], all_y[-1]
if not emit(TRUNK_X, y_lo, TRUNK_X, y_hi, 'trunk'):
    sys.exit('trunk blocked')

# 2) 每个 SMD 脚 -> 主干（水平）
fails = []
for p in sorted(smd, key=lambda q: q['y']):
    if not emit(p['x'], p['y'], TRUNK_X, p['y'], 'R%s.%s' % (p['des'], p['pad'])):
        fails.append(p)

# 3) J1 两个 TH 焊盘 -> 主干
for p in ths:
    # 先水平到 (TRUNK_X, 该脚 y)，再并入主干
    ty = p['y']
    if not emit(p['x'], ty, TRUNK_X, ty, 'J1.%s-horiz' % p['pad']):
        fails.append(p)

print('\nsegments=%d  fails=%d' % (len(segs_out), len(fails)))
for p in fails:
    print('  FAIL', p['des'], p['pad'], p['x'], p['y'])

# 写进计划
for e in plan:
    if e['net'] == '+VLED':
        e['lines'] = segs_out
        e['failed'] = False
        break
else:
    plan.append(dict(net='+VLED', width=RR.TRACK_W, lines=segs_out, vias=[], failed=False))

out = A + r'\b1_plan_v12.json'
json.dump(plan, io.open(out, 'w', encoding='utf-8'), ensure_ascii=False)
print('[out]', out, 'nets', len(plan), 'lines', sum(len(x['lines']) for x in plan))
