import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, '.work', 'auth')
dump = json.load(open(os.path.join(AUTH, 'b1_dump_final.json'), encoding='utf-8'))
build = json.load(open(os.path.join(AUTH, 'B04R_build.json'), encoding='utf-8'))['boards'][0]
pads = {}
for c in dump['components']:
    for p in c['pads']:
        pads[(c['designator'], str(p['padNumber']))] = {
            'ref': c['designator'], 'pad': str(p['padNumber']),
            'x': p['x'], 'y': p['y'], 'layer': p['layer'],
            'net': p['net'], 'shape': p.get('shape'),
        }
J1 = next(c for c in dump['components'] if c['designator'] == 'J1')
j1_pads = {str(p['padNumber']): p for p in J1['pads']}
power = set(build['power'])
external = set(build['external'])
conn = {str(k): v for k, v in build['conn_pinmap'].items()}

def mst_len(points):
    n = len(points)
    if n < 2:
        return 0.0
    used = [False] * n
    dist = [10**18] * n
    dist[0] = 0
    total = 0.0
    for _ in range(n):
        u = min((i for i in range(n) if not used[i]), key=lambda i: dist[i])
        used[u] = True
        total += dist[u]
        for v in range(n):
            if not used[v]:
                d = abs(points[u][0] - points[v][0]) + abs(points[u][1] - points[v][1])
                if d < dist[v]:
                    dist[v] = d
    return total

nets = []
for name, members in build['nets'].items():
    valid = []
    for ref, pad in members:
        p = pads.get((ref, str(pad)))
        if p:
            valid.append(dict(p))
    # external J1 pin is a net label on the connector, not present in build['nets'] members
    j1p = next((p for p, n in conn.items() if n == name), '')
    if j1p:
        p = j1_pads.get(j1p)
        if p:
            valid.append({'ref': 'J1', 'pad': j1p, 'x': p['x'], 'y': p['y'], 'layer': p['layer'], 'net': name, 'shape': p.get('shape')})
    if not valid:
        # empty net altogether: keep as a single J1 pin if mapped
        continue
    xs = [p['x'] for p in valid]
    ys = [p['y'] for p in valid]
    j1 = [p for p in valid if p['ref'] == 'J1']
    nonj1 = [p for p in valid if p['ref'] != 'J1']
    led_refs = [p['ref'] for p in valid if p['ref'].startswith('LED')]
    is_led_local = len(valid) == 2 and len(led_refs) == 1 and any(p['ref'].startswith(('R', 'Q')) for p in nonj1)
    is_driver_local = len(valid) == 2 and not led_refs and any(p['ref'].startswith('Q') for p in valid) and any(p['ref'].startswith('R') for p in valid)
    is_power = name in power
    is_ext = name in external
    if is_power:
        cls = 'POWER'
    elif is_ext:
        cls = 'J1_SIGNAL'
    elif is_led_local or is_driver_local:
        cls = 'LED_LOCAL'
    else:
        cls = 'IC_INTERNAL'
    nets.append({
        'net': name,
        'class': cls,
        'n': len(valid),
        'pins': valid,
        'bbox': [round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2)],
        'mst': round(mst_len([(p['x'], p['y']) for p in valid]), 1),
        'j1_pin': j1p,
        'j1_y': round(j1[0]['y'], 2) if j1 else None,
        'other_pins': ', '.join(f"{p['ref']}.{p['pad']}" for p in nonj1),
        'other_y_min': round(min((p['y'] for p in nonj1), default=0), 2),
        'other_y_max': round(max((p['y'] for p in nonj1), default=0), 2),
    })

nets.sort(key=lambda d: ({'POWER': 0, 'J1_SIGNAL': 1, 'IC_INTERNAL': 2, 'LED_LOCAL': 3}[d['class']], -d['mst'], d['net']))
json.dump({'board': 1, 'stack': {'top': 1, 'bottom': 2, 'inner1': 15, 'inner2': 16, 'inner3': 17, 'inner4': 18}, 'nets': nets}, open(os.path.join(AUTH, 'b1_route_plan_data.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for cls in ['POWER', 'J1_SIGNAL', 'IC_INTERNAL', 'LED_LOCAL']:
    sub = [n for n in nets if n['class'] == cls]
    print(cls, 'nets', len(sub), 'pins', sum(n['n'] for n in sub), 'sum_mst', round(sum(n['mst'] for n in sub), 0))
print('\nJ1 signals:')
for n in sorted((n for n in nets if n['class'] == 'J1_SIGNAL'), key=lambda d: int(d['j1_pin'] or 999)):
    if n['j1_pin']:
        print(f"J1.{n['j1_pin']:>2s} y={n['j1_y']:7.1f} -> {n['other_pins']:48s} bbox={n['bbox']} mst={n['mst']}")
