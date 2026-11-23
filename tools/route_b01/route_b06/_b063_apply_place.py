#!/usr/bin/env python3
"""Apply B06-3 placement layout through the current easyeda CLI (pcb modify)."""
import json, os, subprocess, sys

BASE = 'tools/route_b01/route_b06/'
WIN = '018236c9-86ef-4680-9844-9c1172b1c983'
DOC = '3faffcdc699b4571'
env = dict(os.environ)
env['MSYS_NO_PATHCONV'] = '1'
PIN = ['--window', WIN, '--doc', DOC]

dump = json.load(open(BASE + '_b063_place_noroute.json', encoding='utf-8'))
pid = {c['designator']: c['primitiveId'] for c in dump['components']}
layout = json.load(open(BASE + '_b063_place_layout.json', encoding='utf-8'))

results = []
for des, p in sorted(layout.items()):
    i = pid.get(des)
    if not i:
        results.append({'des': des, 'ok': False, 'err': 'missing primitiveId'})
        continue
    patch = json.dumps({'x': p['x'], 'y': p['y']}, separators=(',', ':'))
    args = ['easyeda', 'pcb', 'modify', '--id', i, '--patch', patch] + PIN
    r = subprocess.run(args, capture_output=True, text=True, env=env,
                       timeout=120, encoding='utf-8', errors='replace')
    out = (r.stdout or '') + (r.stderr or '')
    ok = r.returncode == 0 and '"ok": true' in out and '"error"' not in out
    # readback values
    ax = ay = None
    try:
        o = json.JSONDecoder().raw_decode(out, out.find('{'))[0]
        rv = (o.get('result') or {})
        ax = rv.get('x'); ay = rv.get('y')
        if ax is None: ax = rv.get('after', {}).get('x')
        if ay is None: ay = rv.get('after', {}).get('y')
    except Exception:
        pass
    results.append({'des': des, 'id': i, 'ok': ok, 'rc': r.returncode,
                    'x': p['x'], 'y': p['y'], 'ax': ax, 'ay': ay,
                    'tail': out[-300:] if not ok else ''})
    print('%s %-8s -> (%.2f, %.2f) rc=%s' % ('OK ' if ok else 'ERR', des, p['x'], p['y'], r.returncode), flush=True)
    if not ok:
        print(out[-600:], flush=True)

json.dump(results, open(BASE + '_b063_place_apply_result.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)
bad = [r for r in results if not r['ok']]
print('applied=%d bad=%d' % (len(results) - len(bad), len(bad)), flush=True)
sys.exit(1 if bad else 0)
