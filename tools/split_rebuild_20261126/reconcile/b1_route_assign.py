import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, '.work', 'auth')
d = json.load(open(os.path.join(AUTH, 'b1_route_plan_data.json'), encoding='utf-8'))
nets = d['nets']
LAYER_NAME = {1: 'L1 Top', 2: 'L2 Bottom', 15: 'L15 Inner1', 16: 'L16 Inner2', 17: 'L17 Inner3', 18: 'L18 Inner4'}

def j1_layer(pin):
    p = int(pin)
    if 11 <= p <= 16: return 15
    if 17 <= p <= 22: return 16
    if 23 <= p <= 28: return 17
    if 29 <= p <= 34: return 18
    if 35 <= p <= 39: return 1
    return None

def has_rbase(n):
    return any(p['ref'].startswith('R') and p['x'] > 3300 for p in n['pins'])

def layer_for(n):
    if n['class'] == 'POWER':
        return None
    if n['net'] == 'LEDPWR_A':
        return None
    if n['net'] == 'C1_ACC31':
        return 18
    if n['class'] == 'J1_SIGNAL':
        return j1_layer(n['j1_pin'])
    if n['class'] == 'LED_LOCAL':
        return 2
    if has_rbase(n):
        return 18
    if n['mst'] >= 2500:
        return 15
    if n['mst'] >= 1500:
        return 16
    if n['mst'] >= 800:
        return 17
    return 1

CRITICAL = {'CLK', 'C1_REQ_START', 'C1_REQ_QSTB', '/B04_S07_CONV1/C1_ACC_MR_N', '/B04_S07_CONV1/C1_ACC_LD', '/B04_S07_CONV1/C1_ACCSUM_C3'}

def prio(n):
    if n['net'] == 'CLK': return 1
    if n['net'] in CRITICAL: return 2
    if n['class'] == 'J1_SIGNAL': return 10 + int(n['j1_pin'] or 99)
    if n['class'] == 'IC_INTERNAL':
        if n['n'] >= 8: return 30
        if n['mst'] >= 2500: return 31
        if n['mst'] >= 1500: return 32
        if n['mst'] >= 800: return 33
        return 34
    if n['class'] == 'LED_LOCAL': return 60
    return 70

for n in nets:
    n['planned_layer'] = layer_for(n)
    if n['planned_layer'] is None and n['net'] == 'LEDPWR_A':
        n['planned_layer_name'] = 'NO-ROUTE'
    else:
        n['planned_layer_name'] = LAYER_NAME.get(n['planned_layer'], 'USER-POWER')
    n['priority'] = prio(n)
    if n['class'] == 'POWER':
        n['strategy'] = '用户铺铜/铺岛；AI 不布'
        n['via_budget'] = None
    elif n['class'] == 'J1_SIGNAL':
        if n['j1_pin'] == '40':
            n['strategy'] = '仅连接器标签，B1 本地无成员；不布线'
            n['via_budget'] = 0
        elif has_rbase(n):
            n['strategy'] = 'J1 同层主干；Rbase SMD 焊盘处 1 个过孔'
            n['via_budget'] = 1
        else:
            parity = 'odd' if int(n['j1_pin']) % 2 else 'even'
            n['strategy'] = ('J1 同层直连；' + ('奇脚直出' if parity == 'odd' else '偶脚经 y+50 间隙 45° 出线') + '；H/V/45° 单层')
            n['via_budget'] = 0
    elif n['class'] == 'LED_LOCAL':
        n['strategy'] = 'L2 背面 LED 本地；+VLED/GND 属用户；不跨层'
        n['via_budget'] = 0
    elif n['class'] == 'IC_INTERNAL':
        if has_rbase(n):
            n['strategy'] = '内层主干到 Rbase 旁，Rbase 焊盘处 1 个过孔；其余 TH 焊盘同层'
            n['via_budget'] = 1
        elif n['mst'] >= 2500:
            n['strategy'] = 'L15 水平主干；TH 焊盘直连，0 过孔'
            n['via_budget'] = 0
        elif n['mst'] >= 1500:
            n['strategy'] = 'L16 垂直/斜向主干；TH 焊盘直连，0 过孔'
            n['via_budget'] = 0
        elif n['mst'] >= 800:
            n['strategy'] = 'L17 次水平/斜向；0 过孔'
            n['via_budget'] = 0
        else:
            n['strategy'] = 'L1 顶层局部短接；0 过孔'
            n['via_budget'] = 0
    else:
        n['strategy'] = '未分类'
        n['via_budget'] = 0

nets.sort(key=lambda n: (n['priority'], n['net']))
# write json
out = {'board': 1, 'stack': d['stack'], 'layer_names': LAYER_NAME, 'nets': nets}
json.dump(out, open(os.path.join(AUTH, 'b1_route_plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# summary counts
from collections import Counter
print('class:', Counter(n['class'] for n in nets))
print('layers:', Counter(n['planned_layer_name'] for n in nets))
print('via_budget all:', Counter(n['via_budget'] for n in nets))
print('\nJ1 table:')
for n in sorted((n for n in nets if n['class'] == 'J1_SIGNAL'), key=lambda n: int(n['j1_pin'] or 99)):
    if n['j1_pin'] == '40': continue
    print(f"J1.{n['j1_pin']} {n['planned_layer_name']:12s} y={n['j1_y']:.1f} -> {n['other_pins']} | bbox={n['bbox']} mst={n['mst']}")
print('\nlong internal:')
for n in sorted((n for n in nets if n['class'] == 'IC_INTERNAL' and n['mst'] >= 2500), key=lambda n: -n['mst']):
    print(f"{n['net'][:42]:42s} n={n['n']:2d} {n['planned_layer_name']:12s} via{n['via_budget']} mst={n['mst']:7.0f} pins={n['other_pins'][:110]}")
