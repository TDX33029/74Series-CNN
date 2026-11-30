import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, '.work', 'auth', 'b1_dump_final.json'), encoding='utf-8'))
for c in sorted(d['components'], key=lambda c: (-c['x'], c['y'])):
    b = c['bbox']
    print(f"{c['designator']:6s} L{c['layer']} rot{c['rotation']:3d} x{c['x']:7.1f} y{c['y']:7.1f}  {str(c.get('device',''))[:24]:24s} bbox({b['minX']:.0f},{b['minY']:.0f})-({b['maxX']:.0f},{b['maxY']:.0f})")
