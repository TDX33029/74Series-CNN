#!/usr/bin/env python3
"""离线布局验证器（不碰EDA）：用数据包焊盘几何模拟DRC + 用户硬性规则。

用法:
    python tools/offline_verify.py <board_data.json> <plan.json>

plan.json 结构（必须覆盖除 J 排针外的全部器件）:
{
  "board": "B06-1_CONV2",
  "placements": [{"des":"U8066","x":1234.5,"y":-800,"rot":90,"layer":1}, ...],
  "ledGroups": {"power":[...],"control":[...],"data":[...]},   # 可选
  "notes": "..."
}

坐标约定（B系列实测）: y 向下为负；板框 R polygon ["R",rx,ry,w,h] 覆盖
x∈[rx,rx+w], y∈[ry-h,ry]。旋转正方向=屏显逆时针，y下坐标系矩阵
R(θ): (x,y)->(x·cosθ+y·sinθ, -x·sinθ+y·cosθ)。
器件改旋转时: padWorld = 新origin + R(Δrot)·(padAbsOld - originOld)，
pad世界旋转 = pad原rotation + Δrot。
"""
import json
import math
import sys


def rot_xy(dx, dy, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (dx * c + dy * s, -dx * s + dy * c)


def pad_bbox(w, h, deg):
    d = abs(((deg % 180) + 180) % 180)
    if d < 45 or d > 135:
        return w, h
    return h, w


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    bd = json.load(open(sys.argv[1], encoding='utf-8'))
    plan = json.load(open(sys.argv[2], encoding='utf-8'))

    outline = bd['outline'][0]['poly']
    rx, ry, rw, rh = outline[1], outline[2], outline[3], outline[4]
    ox0, ox1 = rx, rx + rw
    oy0, oy1 = ry - rh, ry

    orig = {c['des']: c for c in bd['comps']}
    pl = {p['des']: p for p in plan['placements']}
    fails, warns = [], []

    jset = {d for d in orig if d.startswith('J')}
    need = set(orig) - jset
    missing = need - set(pl)
    if missing:
        fails.append(f'plan 缺少 {len(missing)} 个器件: {sorted(missing)[:8]}')
    extra = set(pl) - set(orig)
    if extra:
        fails.append(f'plan 含未知位号: {sorted(extra)[:8]}')
    if missing or extra:
        print('FAIL:', fails[-2:] if fails else '')
        sys.exit(1)

    # ---- 世界焊盘 ----
    world = []  # (des, layer(1正/2背), x, y, hw, hh, net, isTH)
    for des, p in pl.items():
        c = orig[des]
        dxr = p.get('rot', c['rot']) - c['rot']
        ox, oy = c['x'], c['y']
        for pin in c['pins']:
            if pin.get('__err'):
                continue
            shp = pin['pad']
            w, h = shp[1], shp[2]
            relx, rely = pin['x'] - ox, pin['y'] - oy
            if abs(dxr) > 0.01:
                relx, rely = rot_xy(relx, rely, dxr)
            wx, wy = p['x'] + relx, p['y'] + rely
            pw, ph = pad_bbox(w, h, pin.get('rot', 0) + dxr)
            layer = 1 if p.get('layer', c['layer']) == 1 else 2
            world.append((des, layer, wx, wy, pw / 2, ph / 2, pin.get('net', ''), True))

    n_th1 = sum(1 for w in world if w[1] == 1)
    n_back = sum(1 for w in world if w[1] == 2)
    print(f'器件 {len(pl)}  世界焊盘 {len(world)} (正面 {n_th1} / 背面层 {n_back})')
    print(f'板框 x[{ox0:.0f},{ox1:.0f}] y[{oy0:.0f},{oy1:.0f}]')

    # ---- 1. 同层焊盘间距（不同网络，模拟Clearance）----
    MIN_EDGE = 6.0
    worst = []
    for i in range(len(world)):
        _, l1, x1, y1, a1, b1, n1, _ = world[i]
        for j in range(i + 1, len(world)):
            _, l2, x2, y2, a2, b2, n2, _ = world[j]
            if l1 != l2 or (n1 and n1 == n2):
                continue
            dx = abs(x1 - x2) - (a1 + a2)
            dy = abs(y1 - y2) - (b1 + b2)
            sep = max(dx, dy)
            if sep < MIN_EDGE:
                worst.append((round(sep, 1), world[i][0], world[j][0], round(x1), round(y1), round(x2), round(y2)))
    worst.sort()
    if worst:
        fails.append(f'同层焊盘边距<6mil 共{len(worst)}处, 最差10: {worst[:10]}')
    else:
        print(f'同层焊盘边距: 全部 ≥ {MIN_EDGE}mil ✓')

    # ---- 2. 背面SMD vs 正面TH 中心距 ≥88 ----
    front_th = [w for w in world if w[1] == 1]
    back = [w for w in world if w[1] == 2]
    bad_z = []
    for b in back:
        for f in front_th:
            d = math.hypot(b[2] - f[2], b[3] - f[3])
            if d < 88:
                bad_z.append((round(d, 1), b[0], f[0]))
    bad_z.sort()
    if bad_z:
        fails.append(f'背面SMD↔正面TH 中心距<88 共{len(bad_z)}处, 最差10: {bad_z[:10]}')
    else:
        print('背面SMD↔正面TH 中心距: 全部 ≥88 ✓')

    # ---- 3. 板框包含（焊盘缘距框≥10 FAIL / <12 WARN）----
    marge_bad, marge_warn = [], []
    for des, l, x, y, a, b, net, _ in world:
        d = min(x - a - ox0, ox1 - x - a, y - b - oy0, oy1 - y - b)
        if d < 10:
            marge_bad.append((round(d, 1), des, round(x), round(y)))
        elif d < 12:
            marge_warn.append((round(d, 1), des))
    if marge_bad:
        fails.append(f'焊盘越界/距板框<10mil 共{len(marge_bad)}: {marge_bad[:10]}')
    else:
        print(f'板框包含: 全部焊盘在框内 ✓ (边距<12mil 警告 {len(marge_warn)} 处)')

    # ---- 4. LED 规则 ----
    leds = [(des, pl[des]) for des in pl if des.startswith('LED')]
    if not leds:
        fails.append('未找到 LED')
    else:
        bad = [d for d, p in leds if p['layer'] != 1 or abs(p['rot']) > 1]
        if bad:
            fails.append(f'LED 未全部正面 rot=0: {bad[:6]}')
        xs = [p['x'] for _, p in leds]
        if max(xs) - min(xs) > 2:
            fails.append(f'LED 非单列: x {min(xs):.1f}~{max(xs):.1f}')
        ys = sorted(p['y'] for _, p in leds)
        diffs = [round(ys[i + 1] - ys[i], 1) for i in range(len(ys) - 1)]
        within = [d for d in diffs if d <= 150]
        seps = [d for d in diffs if 150 < d <= 300]
        over = [d for d in diffs if d > 300]
        if over:
            fails.append(f'LED 有 >300mil 异常间断: {over}')
        n_groups = len(seps) + 1
        print(f'LED {len(leds)} 颗 x={min(xs):.1f} 组内节距 max={max(within) if within else 0} 组间={seps} => {n_groups} 组')
        if n_groups != 3:
            warns.append(f'LED 推定 {n_groups} 组（期望3）')
        max_chip_x = max(w[2] + w[4] for w in front_th if not w[0].startswith('LED'))
        if min(xs) <= max_chip_x:
            fails.append('LED 列不在所有芯片右侧')
        gap_right = ox1 - max(xs)
        if gap_right > 150:
            warns.append(f'LED 列距板框右缘 {gap_right:.0f}mil（惯例应贴右缘 30~110）')

        # 模块同 y
        # 2026-11-21 修正：LEDP 电源灯行按 verify_layout.py 语义允许 RP 或 R 覆盖
        # （原版把 RP 排除出 R 桶却仍要求 LEDP 行有普通 R —— 对 40R=20模块×2 的板
        #  （如 B06 系列）数学上不可满足；B06-1 姊妹板同结构，任务书亦明确"LEDP1 同 y 放 RP1"）
        qy, ry_, rpy_ = {}, {}, {}
        for des, p in pl.items():
            if des.startswith('Q') and p['layer'] == 2:
                qy.setdefault(round(p['y'], 1), []).append(des)
            if (des.startswith('R')) and p['layer'] == 2 and not des.startswith('RP'):
                ry_.setdefault(round(p['y'], 1), []).append(des)
            if des.startswith('RP') and p['layer'] == 2:
                rpy_.setdefault(round(p['y'], 1), []).append(des)
        if any(des.startswith('Q') and pl[des]['layer'] != 2 for des in pl):
            fails.append('存在未翻背面的 Q')
        if any(des.startswith('R') and pl[des]['layer'] != 2 for des in pl):
            fails.append('存在未翻背面的 R/RP')
        ok_m, bad_m = 0, []
        for des, p in leds:
            ky = round(p['y'], 1)
            if des.startswith('LEDP') or 'PWR' in des.upper():
                if (ky in rpy_ and rpy_[ky]) or (ky in ry_ and ry_[ky]):
                    ok_m += 1
                else:
                    bad_m.append((des, 'no RP/R same y'))
                continue
            q = qy.get(ky, [])
            r = ry_.get(ky, [])
            if q and len(r) >= 2:
                ok_m += 1
            else:
                bad_m.append((des, f'Q={q} R={r}'))
        print(f'模块同y覆盖: {ok_m}/{len(leds)}')
        if bad_m:
            fails.append(f'模块不就近 LED: {bad_m[:8]}')

    if plan.get('ledGroups'):
        g = plan['ledGroups']
        print(f"ledGroups: power={len(g.get('power', []))} control={len(g.get('control', []))} data={len(g.get('data', []))}")
        allg = g.get('power', []) + g.get('control', []) + g.get('data', [])
        if sorted(allg) != sorted(d for d, _ in leds):
            warns.append('ledGroups 与 LED 位号集合不一致')

    print('\n================ 离线验证结论 ================')
    for w in warns:
        print('WARN:', w)
    if fails:
        for f in fails:
            print('FAIL:', f)
        print('结果: FAIL')
        sys.exit(1)
    print('结果: PASS（离线几何+规则全过；执行后仍需EDA真DRC兜底）')


if __name__ == '__main__':
    main()
