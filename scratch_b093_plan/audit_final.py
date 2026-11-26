"""Independent audit of deepseek_plan.json against the authoritative snapshot.

Checks, per planned net and cumulatively:
  1. every planned net exists in needs_unplanned and is not a power net
  2. all coordinates lie inside outline.bbox
  3. connectivity: pads + lines + vias form one electrical net
  4. clearance with exact geometry:
       track-to-foreign-pad   >= 5.98
       track-to-foreign-track >= 4.02   (edge-to-edge, same layer)
       track-to-foreign-via   >= 5.98
       via-to-foreign-pad     >= 5.98
       via-to-foreign-track   >= 5.98
       via-to-foreign-via     >= 5.98
     against (a) applied copper of the 138 nets + power pads, (b) other planned nets
  5. H/V/45 degree compliance
"""
import json, sys, math
from collections import Counter, defaultdict
from shapely.geometry import LineString, Point
sys.path.insert(0, 'scratch_b093_plan')
import core

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
PLAN = sys.argv[1] if len(sys.argv) > 1 else 'tools/routing_batch/plans/B09-3_FC2/deepseek_plan.json'
BRIEF = 'tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json'

dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open(BRIEF, encoding='utf-8'))
plan = json.load(open(PLAN, encoding='utf-8'))
targets = brief['needs_unplanned']
POWER = {'GND', '+5V', '+VLED'}

b = core.Board(dump, step=2.5)
idx = core.ExactIndex(b)
print('plan nets', len(plan))

errs = []
# 1. net membership
for e in plan:
    if e['net'] not in targets:
        errs.append(('not_in_targets', e['net']))
    if e['net'] in POWER:
        errs.append(('power_net', e['net']))
    if e.get('failed'):
        errs.append(('failed_flag', e['net']))

# 2. bbox
ob = dump['outline']['bbox']
for e in plan:
    for ln in e['lines']:
        for (x, y) in ((ln['X1'], ln['Y1']), (ln['X2'], ln['Y2'])):
            if not (ob['minX'] <= x <= ob['maxX'] and ob['minY'] <= y <= ob['maxY']):
                errs.append(('out_of_bbox', e['net'], x, y))
    for (x, y) in e['vias']:
        if not (ob['minX'] <= x <= ob['maxX'] and ob['minY'] <= y <= ob['maxY']):
            errs.append(('via_out_of_bbox', e['net'], x, y))

# 3+4. connectivity and clearance
for e in plan:
    net = e['net']
    lines = [(ln['Layer'], ln['X1'], ln['Y1'], ln['X2'], ln['Y2']) for ln in e['lines']]
    vias = [(v[0], v[1]) for v in e['vias']]
    idx.add_plan(net, lines, vias)

conn_bad, clear_bad = [], {}
for e in plan:
    net = e['net']
    lines = [(ln['Layer'], ln['X1'], ln['Y1'], ln['X2'], ln['Y2']) for ln in e['lines']]
    vias = [(v[0], v[1]) for v in e['vias']]
    if not idx.connectivity(net, lines, vias):
        conn_bad.append(net)
    bad = idx.check(net, lines, vias)
    if bad:
        clear_bad[net] = bad

# 5. angle compliance
ang = Counter()
for e in plan:
    for ln in e['lines']:
        dx = ln['X2'] - ln['X1']
        dy = ln['Y2'] - ln['Y1']
        if abs(dy) < 1e-9:
            ang['H'] += 1
        elif abs(dx) < 1e-9:
            ang['V'] += 1
        elif abs(abs(dx) - abs(dy)) < 1e-6:
            ang['D45'] += 1
        else:
            ang['OTHER'] += 1

nl = sum(len(e['lines']) for e in plan)
nv = sum(len(e['vias']) for e in plan)
length = sum(math.hypot(ln['X2'] - ln['X1'], ln['Y2'] - ln['Y1']) for e in plan for ln in e['lines'])
layers = Counter(ln['Layer'] for e in plan for ln in e['lines'])

print('\n=== STRUCTURE')
print('  nets %d, lines %d, vias %d, total length %.0f mil' % (len(plan), nl, nv, length))
print('  layers (plan index -> board layer):',
      {k: (v, [1, 2, 15, 16, 17, 18][k]) for k, v in sorted(layers.items())})
print('  angles:', dict(ang), '| H/V/45 share %.2f%%' % (
    100.0 * (ang['H'] + ang['V'] + ang['D45']) / max(1, sum(ang.values()))))
print('\n=== ERRORS')
print('  membership/bbox/failed:', len([x for x in errs if x[0] in
      ('not_in_targets', 'power_net', 'failed_flag', 'out_of_bbox', 'via_out_of_bbox')]))
for x in errs[:10]:
    print('   ', x)
print('  connectivity failures:', len(conn_bad), conn_bad[:8])
print('  clearance violations:', len(clear_bad), 'nets')
for n, v in list(clear_bad.items())[:8]:
    print('   ', n, v[:4])
print('\nRESULT:', 'PASS' if (not errs and not conn_bad and not clear_bad) else 'FAIL')

out = {
    'nets': len(plan), 'lines': nl, 'vias': nv, 'length_mil': round(length, 1),
    'layers': {str(k): v for k, v in layers.items()},
    'angles': dict(ang),
    'h_v_45_share_pct': round(100.0 * (ang['H'] + ang['V'] + ang['D45']) / max(1, sum(ang.values())), 2),
    'structure_errors': len([x for x in errs]),
    'connectivity_failures': conn_bad,
    'clearance_violations': {k: len(v) for k, v in clear_bad.items()},
    'result': 'PASS' if (not errs and not conn_bad and not clear_bad) else 'FAIL',
}
json.dump(out, open(PLAN.replace('.json', '_audit.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote', PLAN.replace('.json', '_audit.json'))
