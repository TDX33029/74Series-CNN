import json, math, collections

d = json.load(open('board_before.json', encoding='utf-8'))

def dist(a,b): return math.hypot(a[0]-b[0], a[1]-b[1])

pwr_vias = collections.defaultdict(list)
for v in d['copper']['vias']:
    if v.get('net') in ('+5V','+VLED','GND'):
        pwr_vias[v['net']].append((v['x'], v['y']))

# power pads
pads = collections.defaultdict(list)
for c in d['components']:
    for p in c.get('pads', []):
        if p.get('net') in ('+5V','+VLED','GND'):
            pads[p['net']].append((c['designator']+'.'+p.get('padNumber','?'), p['x'], p['y'], p['layer']))

print('=== +VLED resistor pad -> nearest VLED via (mil) ===')
rpads = sorted([p for p in pads['+VLED'] if p[0].startswith('R')], key=lambda z:z[2])
for name,x,y,layer in rpads:
    ds = sorted((dist((x,y),v), v) for v in pwr_vias['+VLED'])
    print(f'  {name:<10} pad({x:8.1f},{y:9.1f})  nearest via {ds[0][1]} d={ds[0][0]:7.1f}mil  {"OK" if ds[0][0]<100 else "FAR"}')

print('\n=== +5V pad -> nearest +5V via ===')
for name,x,y,layer in sorted(pads['+5V'], key=lambda z:z[1]):
    ds = sorted((dist((x,y),v), v) for v in pwr_vias['+5V'])
    print(f'  {name:<10} pad({x:8.1f},{y:9.1f}) L{layer}  nearest +5V via d={ds[0][0]:7.1f}mil')

print('\n=== GND SMD pad (layer 2) -> nearest GND via ===')
gsmd=[p for p in pads['GND'] if p[3]==2]
for name,x,y,layer in sorted(gsmd, key=lambda z:z[2]):
    ds = sorted((dist((x,y),v), v) for v in pwr_vias['GND'])
    print(f'  {name:<10} pad({x:8.1f},{y:9.1f})  nearest GND via d={ds[0][0]:7.1f}mil')

print('\n=== via count summary ===')
for net in ['+VLED','+5V','GND']:
    print(f'  {net}: {len(pwr_vias[net])} vias')
