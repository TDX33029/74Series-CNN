import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, '.work', 'auth', 'b1_route_plan_data.json'), encoding='utf-8'))['nets']
for name in sys.argv[1:]:
    n = next(n for n in d if n['net'] == name)
    print('---', name, n['bbox'], 'mst', n['mst'], 'class', n['class'])
    for p in n['pins']:
        print(f" {p['ref']}.{p['pad']} ({p['x']:.1f},{p['y']:.1f}) L{p['layer']}")
