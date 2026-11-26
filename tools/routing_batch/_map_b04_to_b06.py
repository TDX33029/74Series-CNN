#!/usr/bin/env python3
"""Map B04-2 components to B06-2 by footprint shape + relative position rank.

Both boards share the same layout pattern but use different designators and
slightly different coordinates. B06-2 has the verified (clearance-free)
placement, so its coordinates become the target for B04-2.
"""
import json
from collections import defaultdict

P = 'tools/routing_batch/data/%s.json'


def comps(n):
    d = json.load(open(P % n, encoding='utf-8'))
    out = []
    for c in d.get('components', []):
        ref = c.get('designator') or c.get('ref') or c.get('name')
        ps = c.get('pads') or []
        xs = [p['x'] for p in ps if isinstance(p.get('x'), (int, float))]
        ys = [p['y'] for p in ps if isinstance(p.get('y'), (int, float))]
        if not xs or not ys:
            continue
        out.append({'ref': ref, 'x': c.get('x'), 'y': c.get('y'),
                    'rotation': c.get('rotation'), 'layer': c.get('layer'),
                    'npads': len(ps), 'w': round(max(xs) - min(xs), 1),
                    'h': round(max(ys) - min(ys), 1),
                    'pid': c.get('primitiveId')})
    return out


def group_key(c):
    return (c['npads'], round(c['w'] / 20) * 20, round(c['h'] / 20) * 20)


A = comps('B04-2_CONV1')
B = comps('B06-2_CONV2')
ga, gb = defaultdict(list), defaultdict(list)
for c in A:
    ga[group_key(c)].append(c)
for c in B:
    gb[group_key(c)].append(c)

mapping = []
unmatched = []
for key, ca in ga.items():
    cb = gb.get(key, [])
    # sort both by (y, x) so same relative position maps together
    ca.sort(key=lambda c: (c['y'] or 0, c['x'] or 0))
    cb.sort(key=lambda c: (c['y'] or 0, c['x'] or 0))
    if len(ca) != len(cb):
        unmatched.append((key, len(ca), len(cb)))
        n = min(len(ca), len(cb))
    else:
        n = len(ca)
    for a, b in zip(ca[:n], cb[:n]):
        mapping.append({'src_ref': a['ref'], 'src_pid': a['pid'],
                        'dst_ref': b['ref'],
                        'from': [a['x'], a['y'], a['rotation'], a['layer']],
                        'to': [b['x'], b['y'], b['rotation'], b['layer']],
                        'npads': a['npads'], 'kind': str(key)})

print('mapping entries', len(mapping), 'unmatched groups', unmatched)
changed = [m for m in mapping
           if any(abs((m['from'][i] or 0) - (m['to'][i] or 0)) > 0.5
                  for i in range(2)) or m['from'][2] != m['to'][2]
           or m['from'][3] != m['to'][3]]
print('components needing move:', len(changed))
json.dump(mapping, open('tools/routing_batch/plans/B04-2_CONV1/layout_map.json',
                        'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print('\nSample 30 moves (src -> dst coords):')
for m in changed[:30]:
    print('  %-10s (%8.1f,%9.1f) -> %-10s (%8.1f,%9.1f)  [npads %d]' % (
        m['src_ref'], m['from'][0] or 0, m['from'][1] or 0,
        m['dst_ref'], m['to'][0] or 0, m['to'][1] or 0, m['npads']))

# write move script payload (only changed, excluding fixed connector/ref if needed)
moves = [{'pid': m['src_pid'], 'ref': m['src_ref'],
          'x': m['to'][0], 'y': m['to'][1],
          'rotation': m['to'][2], 'layer': m['to'][3]}
         for m in changed]
json.dump(moves, open('tools/routing_batch/plans/B04-2_CONV1/layout_moves.json',
                      'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('\nwrote layout_map.json and layout_moves.json')
