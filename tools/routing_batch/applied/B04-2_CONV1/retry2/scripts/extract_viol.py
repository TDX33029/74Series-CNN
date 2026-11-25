#!/usr/bin/env python3
import json, re, sys, collections
d = json.load(open(sys.argv[1], encoding='utf-8'))
v = [x for x in d['violations'] if x['rule'] == 'Clearance Error']
print('clearance total', len(v), 'objTypes', collections.Counter(x['objType'] for x in v))
rows = []
pat = re.compile(r'^\(([^)]*)\): (\S+) to \(([^)]*)\): (\S+) distance is ([0-9.]+)mm, should be >= ([0-9.]+)mm')
for x in v:
    m = pat.match(x['message'])
    if not m:
        continue
    n1, ref1, n2, ref2, dist, lim = m.groups()
    d1, p1 = ref1.rsplit('_', 1)
    d2, p2 = ref2.rsplit('_', 1)
    rows.append(dict(d1=d1, p1=p1, d2=d2, p2=p2, n1=n1, n2=n2,
                     dist=float(dist), lim=float(lim), x=x['x'], y=x['y'], objs=x['objs']))
print('parsed', len(rows))
pairs = collections.Counter(tuple(sorted((r['d1'], r['d2']))) for r in rows)
print('\n== designator pairs (%d) ==' % len(pairs))
for (a, b), n in sorted(pairs.items(), key=lambda kv: -kv[1]):
    print('%3d  %-8s <-> %-8s' % (n, a, b))
print('\n== distances ==')
print(collections.Counter(round(r['dist'], 3) for r in rows).most_common())
json.dump(rows, open(sys.argv[2], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
