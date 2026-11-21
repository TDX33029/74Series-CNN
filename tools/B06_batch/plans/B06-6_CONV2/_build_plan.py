#!/usr/bin/env python3
"""Build full A+B layout for B06-6_CONV2 per FULL_AB_SPEC.md (offline only).
Usage: python -I _build_plan.py <board.json> <out_layout.json>
"""
import json, sys, re, math
from collections import defaultdict, Counter


def fp_dims(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)


def main():
    board = json.load(open(sys.argv[1], encoding='utf-8'))
    outf = sys.argv[2]
    comps = {c['des']: c for c in board['comps']}
    us = [c for c in board['comps'] if re.match(r'^U\d', c['des'])]
    leds = [c for c in board['comps'] if re.match(r'^LED', c['des'])]
    qs = [c for c in board['comps'] if re.match(r'^Q\d', c['des'])]
    rs = [c for c in board['comps'] if re.match(r'^R\d', c['des'])]
    rps = [c for c in board['comps'] if re.match(r'^RP\d', c['des'])]

    # --- J net -> ideal y (average of J pin y for that net) ---
    j = next(c for c in board['comps'] if c['des'].startswith('J'))
    net_jy = defaultdict(list)
    for p in j['pins']:
        net_jy[p['net']].append(float(p['y']))
    net_jy = {n: sum(v) / len(v) for n, v in net_jy.items()}

    print('=== U ideal y / J connections ===')
    uinfo = {}
    for u in us:
        nets = set(p['net'] for p in u['pins'] if p['net'] and not p['net'].startswith('UNCONNECTED'))
        jnets = [n for n in nets if n in net_jy]
        ideal = sum(net_jy[n] for n in jnets) / len(jnets) if jnets else -1620.0
        L, W = fp_dims(u['fp'])
        uinfo[u['des']] = dict(ideal=ideal, nj=len(jnets), L=L, W=W, nets=nets, jnets=jnets)
        print(f"{u['des']:9s} ideal={ideal:8.1f} nj={len(jnets):2d} L={L:6.1f} W={W:5.1f} "
              f"fp={u['fp'].split('_')[0]}  jnets={sorted(jnets)}")

    # --- LED pairing via nets ---
    def pnet(c, n):
        for p in c['pins']:
            if p['n'] == str(n):
                return p['net']
        return None

    led_map = {}
    for led in leds:
        if led['des'].startswith('LEDP'):
            continue  # 电源灯无 Q/R，仅配 RP
        p1, p2 = pnet(led, 1), pnet(led, 2)
        # Q whose pin3 == led pin1 net
        qmatch = [q for q in qs if pnet(q, 3) == p1]
        assert len(qmatch) == 1, (led['des'], p1, [q['des'] for q in qmatch])
        q = qmatch[0]
        q1 = pnet(q, 1)
        rsig = [r for r in rs if pnet(r, 1) == q1 and pnet(r, 2) not in ('+VLED', 'GND', '+5V', '')]
        rvled = [r for r in rs if pnet(r, 2) == p2 and pnet(r, 1) == '+VLED']
        assert len(rsig) == 1, (led['des'], q1, [r['des'] for r in rsig])
        assert len(rvled) == 1, (led['des'], p2, [r['des'] for r in rvled])
        led_map[led['des']] = dict(q=q['des'], rsig=rsig[0]['des'], rvled=rvled[0]['des'],
                                   ctrl=pnet(rsig[0], 2), p1=p1, p2=p2)
    used_q = [v['q'] for v in led_map.values()]
    used_r = [v['rsig'] for v in led_map.values()] + [v['rvled'] for v in led_map.values()]
    print(f"\nLED pairing: {len(led_map)} LEDs, Q used={len(set(used_q))}/{len(qs)}, "
          f"R used={len(set(used_r))}/{len(rs)}, leftover R={sorted(set(r['des'] for r in rs)-set(used_r))}")
    for d, v in sorted(led_map.items()):
        print(f"  {d:18s} ctrl={v['ctrl']:52s} Q={v['q']:8s} Rsig={v['rsig']:8s} Rvled={v['rvled']}")

    # --- y slots: 11 data + 9 control + 1 power (standard 21LED template) ---
    # Group by signal semantics: data path = DATA/ACC/RQ/PE/LAST(lo)/CNT? use explicit sets
    # Reference plan_work classification (data=5) expanded to fill 11 slots by data-path semantics.
    data_group = ['LED_DATA7', 'LED_ACC19', 'LED_ACC20', 'LED_ACC21', 'LED_RQ_NEG_N',
                  'LED_OX_LAST_LO_N', 'LED_OY_LAST_LO_N']
    control_group = ['LED_OX_PE_N', 'LED_OY_PE_N', 'LED_OX_EN', 'LED_OY_EN', 'LED_REQ_BUSY',
                     'LED_CNT_RESET_N', 'LED_MEM_STAT_NOE',
                     'LED_MEM_NCE_W', 'LED_MEM_NCE_Q', 'LED_MEM_NCE_OUT',
                     'LED_MEM_NCE_MC', 'LED_MEM_NCE_IN', 'LED_MEM_NCE_B']
    assert len(data_group) == 7 and len(control_group) == 13
    assert set(data_group) | set(control_group) | {'LEDP1'} == set(d['des'] for d in leds)

    def yslots(n1, n2):
        ys = []
        y = -560.0
        for i in range(n1):
            ys.append(y)
            y -= (192.0 if i == n1 - 1 else 122.0)
        for i in range(n2):
            ys.append(y)
            y -= (192.0 if i == n2 - 1 else 122.0)
        return ys

    ylist = yslots(len(data_group), len(control_group)) + [-3140.0]
    assert len(ylist) == 21
    gaps = [round(ylist[i+1]-ylist[i], 1) for i in range(20)]
    print(f"\nLED y slots: {ylist}")
    print(f"LED gaps: {dict(Counter(gaps))}")

    layout = {}
    # LED all at x=3845.5 rot0 layer1
    led_order = data_group + control_group + ['LEDP1']
    for des, y in zip(led_order, ylist):
        layout[des] = dict(x=3845.5, y=float(y), rot=0, layer=1)

    # Q/R layer2: Q x=3535 rot90; Rsig x=3603 rot90; Rvled x=3467 rot90
    for des in data_group + control_group:
        y = layout[des]['y']
        m = led_map[des]
        layout[m['q']] = dict(x=3535.0, y=y, rot=90, layer=2)
        layout[m['rvled']] = dict(x=3467.0, y=y, rot=90, layer=2)
        layout[m['rsig']] = dict(x=3603.0, y=y, rot=90, layer=2)
    # RP far from LED column, at x=3535 rot90 layer2, same y as LEDP1
    layout[rps[0]['des']] = dict(x=3535.0, y=-3140.0, rot=90, layer=2)

    # --- U columns ---
    # 5 columns, 400mil pitch: J(right pad x=176.5) -> U(min pad x>=190) safe;
    # facing-row pad horizontal gap worst case ~13.4mil >=10mil target.
    cols_x = [390.0, 790.0, 1190.0, 1590.0, 1990.0]
    # fixed column groups (from geometry + J-band analysis, 3/3/3/3/1 split)
    bands = [
        ['U8004', 'U8006', 'U8145'],
        ['U8005', 'U8003', 'U8021'],
        ['U8028', 'U8025', 'U8022'],
        ['U8045', 'U8024', 'U8037'],
        ['U15005'],
    ]
    assert sorted(d for b in bands for d in b) == sorted(d['des'] for d in us)

    print(f"\nU bands:")
    for ci, band in enumerate(bands):
        print(f"  C{ci+1} x={cols_x[ci]:.1f}: {band} "
              f"(ideal y={[uinfo[d]['ideal'] for d in band]}, nj={[uinfo[d]['nj'] for d in band]})")

    def pad_y_extent(u):
        # after rot90, pad y offsets = original pad x offsets; return max |offset| and r
        cx, cy = float(u['x']), float(u['y'])
        exts = []
        for p in u['pins']:
            dy0 = abs(float(p['x']) - cx)  # becomes y offset after rot90
            pa = p['pad']; r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
            exts.append((dy0, r))
        return max(e for e, r in exts), max(r for e, r in exts)

    # board y bounds for pad circle: [-3228+11.8, -11.8]
    YBOT = -3228.0 + 11.8
    YTOP = -11.8
    for ci, band in enumerate(bands):
        band_sorted = sorted(band, key=lambda d: -uinfo[d]['ideal'])  # top (less negative) first
        ycur = YTOP
        for k, des in enumerate(band_sorted):
            u = comps[des]
            L, W = uinfo[des]['L'], uinfo[des]['W']
            ec, rc = pad_y_extent(u)
            ytop_limit = YTOP - ec - rc  # max center y (topmost)
            if k == 0:
                y = min(-560.0, ytop_limit)
            else:
                prev = comps[band_sorted[k-1]]
                Lp = uinfo[band_sorted[k-1]]['L']
                ep, rp = pad_y_extent(prev)
                dy = max(ep + ec + rp + rc + 12.0, (Lp + L) / 2 + 8.0)
                y = ycur - dy
                # clamp bottom: ensure this chip's bottommost pad stays inside
                y = max(y, YBOT + ec + rc)
            layout[des] = dict(x=cols_x[ci], y=round(y, 2), rot=90, layer=1)
            ycur = y
        print(f"  C{ci+1} placed: {[(d, layout[d]['y']) for d in band_sorted]}")

    json.dump(layout, open(outf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"\nwrote {outf} with {len(layout)} entries "
          f"(U{len(us)}+LED{len(leds)}+Q{len(qs)}+R{len(rs)}+RP{len(rps)})")


if __name__ == '__main__':
    main()
