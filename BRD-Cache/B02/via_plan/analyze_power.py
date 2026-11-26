import json, collections

d = json.load(open('board_before.json', encoding='utf-8'))
PWR = {'+5V', '+VLED', 'GND'}

# collect pads by net
pads = collections.defaultdict(list)
for c in d['components']:
    for p in c.get('pads', []):
        net = p.get('net', '')
        if net in PWR:
            pads[net].append((c['designator'], p.get('pinNumber', p.get('number', '?')),
                              p.get('x'), p.get('y'), p.get('layer'),
                              p.get('holeSize', p.get('drill', 0)), p.get('specialPad','')))

print('=== pad sample (first component pads structure) ===')
print(json.dumps(d['components'][0]['pads'][0], ensure_ascii=False)[:600])

for net in ['GND','+5V','+VLED']:
    ps = pads[net]
    layers = collections.Counter(p[4] for p in ps)
    print(f'\n=== {net}: {len(ps)} pads, layers={dict(layers)} ===')
    # unique coords
    uniq = {}
    for p in ps:
        key=(round(p[2],3), round(p[3],3))
        uniq[key]=p
    print('  unique coords:', len(uniq))
    for k,p in list(uniq.items())[:8]:
        print(f'    {p[0]}.{p[1]:<5} ({p[2]}, {p[3]}) L{p[4]} hole={p[5]}')

print('\n=== existing vias ===')
vias=d['copper']['vias']
print('count', len(vias))
print('sample', json.dumps(vias[0], ensure_ascii=False)[:500])
nets=collections.Counter(v.get('net','') for v in vias)
print('via nets:', dict(nets))
