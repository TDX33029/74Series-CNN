import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, '.work', 'auth', 'b1_dump_final.json'), encoding='utf-8'))
j = next(c for c in d['components'] if c['designator'] == 'J1')
for p in sorted(j['pads'], key=lambda p: int(p['padNumber'])):
    print(f"{p['padNumber']:>2s} net={p['net']:35s} x={p['x']:8.2f} y={p['y']:8.2f} layer={p['layer']}")
