#!/usr/bin/env python3
"""B04-1_CONV1 离线数据分析：U 芯片几何、列分布、排针理想 y、连接权重、固定对象基线。
仅读取阶段1数据包，不碰 EDA。
"""
import json, sys, re, collections

d = json.load(open(sys.argv[1], encoding='utf-8'))
comps = {c['des']: c for c in d['comps']}


def body_LW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)


def pad_hw(c):
    xs = []
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        xs += [p['x'] - r - c['x'], p['x'] + r - c['x']]
    return max(max(xs), -min(xs)) if xs else 0


def pad_vh(c):
    ys = []
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        ys += [p['y'] - r - c['y'], p['y'] + r - c['y']]
    return max(max(ys), -min(ys)) if ys else 0


# 前缀统计
cnt = collections.Counter()
for c in d['comps']:
    des = c['des']
    for k in ('J', 'LED', 'RP', 'Q', 'R', 'U'):
        if des.startswith(k):
            cnt[k] += 1
            break
    else:
        cnt['OTHER:' + des[:4]] += 1
print('== 器件前缀统计 ==', dict(cnt))

# 板框
for o in d.get('outline', []):
    print('== outline ==', o)

# J 排针
for des, c in comps.items():
    if des.startswith('J'):
        print(f'== J {des} x={c["x"]} y={c["y"]} rot={c["rot"]} layer={c["layer"]} fp={c["fp"][:40]} pins={len(c["pins"])}')
        ys = [p['y'] for p in c['pins']]
        print('   J pin y 范围', min(ys), max(ys))

# LED
leds = [c for c in d['comps'] if c['des'].startswith('LED')]
print('== LED 列 x 分布 ==', collections.Counter(round(c['x']) for c in leds))

# U 芯片表
chips = [c for c in d['comps'] if c['des'].startswith('U')]
print(f'\n== U 芯片 {len(chips)} 片 ==')
print(f'{"des":9s} {"x":>5s} {"y":>7s} {"rot":>4s} {"L":>6s} {"W":>6s} {"HW":>6s} {"VH":>6s} {"fp":>22s}')
info = {}
for c in sorted(chips, key=lambda c: (round(c['x']), -c['y'])):
    L, W = body_LW(c['fp'])
    hw, vh = pad_hw(c), pad_vh(c)
    info[c['des']] = dict(L=L, W=W, HW=hw, VH=vh)
    print(f'{c["des"]:9s} {round(c["x"]):5d} {round(c["y"]):7d} {c["rot"]:4.0f} {L:6.1f} {W or 0:6.1f} {hw:6.1f} {vh:6.1f}  {c["fp"][:22]}')

# 列分布
colx = sorted(set(round(c['x']) for c in chips))
print('\n== U 列 x 分布 ==', colx)
for x in colx:
    cl = [c for c in chips if round(c['x']) == x]
    sumL = sum(info[c['des']]['L'] for c in cl)
    print(f'  x={x:5d}: {len(cl)}片, sumL={sumL:.0f}, 容量余量={3216-sumL:.0f}, '
          + ' '.join(f'{c["des"]}@{round(c["y"])}' for c in sorted(cl, key=lambda c: -c['y'])))

# 排针理想 y 与 npin
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
j = next(c for c in d['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and (p['net'] or '').upper() not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v) / len(v) for n, v in net_y.items()}
print(f'\n== 排针网络数(非电源) == {len(net_y)}, y 范围 {min(net_y.values()):.0f}~{max(net_y.values()):.0f}')

ideal = {}
npin = {}
for c in chips:
    ns = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal[c['des']] = sum(net_y[n] for n in ns) / len(ns) if ns else None
    npin[c['des']] = len(ns)
print('\n== 每片 U 的排针理想y / 连接排针网络数 ==')
for c in sorted(chips, key=lambda c: round(c['x'])):
    dd = c['des']
    print(f'  {dd:9s} x={round(c["x"]):5d} y={round(c["y"]):7d} ideal={ideal[dd] if ideal[dd] is not None else -99999:9.0f} npin={npin[dd]}')

# 芯片间连接权重
uw = collections.Counter()
net2u = collections.defaultdict(set)
for c in chips:
    for p in c['pins']:
        if p['net'] and (p['net'] or '').upper() not in SKIP:
            net2u[p['net']].add(c['des'])
for n, us in net2u.items():
    us = sorted(us)
    for a in range(len(us)):
        for b in range(a + 1, len(us)):
            uw[(us[a], us[b])] += 1
print(f'\n== 芯片间连接对数 == {len(uw)}, 强连接(n>=4)对数 == {sum(1 for v in uw.values() if v>=4)}')
for (a, b), n in uw.most_common(15):
    print(f'  {a:9s}<->{b:9s} n={n}')

# 连 LED 的芯片（输出级）
led_nets = set()
for c in leds:
    for p in c['pins']:
        if p['net']:
            led_nets.add(p['net'])
out = [c['des'] for c in chips if any(p['net'] in led_nets for p in c['pins'])]
print('\n== 连 LED 网络的 U 芯片(输出级候选) ==', sorted(set(out)))

# 固定对象基线（用于核对）
print('\n== 固定对象基线摘要 ==')
for c in d['comps']:
    if c['des'].startswith(('J', 'LED', 'Q', 'R')):
        print(f'  {c["des"]:10s} x={c["x"]:8.2f} y={c["y"]:9.2f} rot={c["rot"]:5.1f} layer={c["layer"]}')
