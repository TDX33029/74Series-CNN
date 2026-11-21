#!/usr/bin/env python3
"""Fixed-object 0-change audit + per-column body gap + layer-band analysis."""
import json, re, math

B = json.load(open('tools/B03_batch/data/B03-2_MEMORY_board.json', encoding='utf-8'))
S = json.load(open('tools/B03_batch/plans/B03-2_MEMORY/sim_dump.json', encoding='utf-8'))

bmap = {c['des']: c for c in B['comps']}
smap = {c['des']: c for c in S['comps']}

print('=== 1. outline polygon ===')
print('board :', json.dumps(B['outline'], ensure_ascii=False, sort_keys=True))
print('dump  :', json.dumps(S['outline'], ensure_ascii=False, sort_keys=True))
print('SAME  :', json.dumps(B['outline'], sort_keys=True) == json.dumps(S['outline'], sort_keys=True))

fixed = [d for d in bmap if not d.startswith('U')]
print('\n=== 2. fixed objects: %d ===' % len(fixed))
diffs = []
for d in sorted(fixed):
    a = json.dumps(bmap[d], ensure_ascii=False, sort_keys=True)
    z = json.dumps(smap.get(d), ensure_ascii=False, sort_keys=True)
    if a != z:
        diffs.append(d)
print('fixed objects compared:', len(fixed), ' changed:', len(diffs))
for d in diffs[:20]:
    print('  CHANGED', d)

print('\n=== 3. counts by type ===')
import collections
def cnt(m):
    c = collections.Counter()
    for d in m:
        if d.startswith('LED'): c['LED'] += 1
        elif d.startswith('RP'): c['RP'] += 1
        elif d.startswith('U'): c['U'] += 1
        elif d.startswith('J'): c['J'] += 1
        elif d.startswith('Q'): c['Q'] += 1
        elif d.startswith('R'): c['R'] += 1
    return dict(c)
print('board :', cnt(bmap))
print('dump  :', cnt(smap))

def fpL(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return float(m.group(1)) * 1000 / 25.4 if m else None

print('\n=== 4. per-column adjacent body gaps ===')
cols = collections.defaultdict(list)
for d in smap:
    if d.startswith('U'):
        cols[round(smap[d]['x'])].append(d)
allgaps = []
for x in sorted(cols):
    seq = sorted(cols[x], key=lambda d: -smap[d]['y'])
    print('col x=%d : %s' % (x, ' '.join('%s@%.2f' % (d, smap[d]['y']) for d in seq)))
    for i in range(len(seq) - 1):
        u, dn = seq[i], seq[i + 1]
        g = smap[u]['y'] - smap[dn]['y'] - (fpL(smap[u]['fp']) + fpL(smap[dn]['fp'])) / 2
        allgaps.append(g)
        print('   %s <-> %s : L=%.1f/%.1f gap=%.2f mil' % (u, dn, fpL(smap[u]['fp']), fpL(smap[dn]['fp']), g))
print('gaps min=%.2f max=%.2f ; zero-touch count=%d' % (min(allgaps), max(allgaps), sum(1 for g in allgaps if g <= 0)))

print('\n=== 5. layer / backside SMD band ===')
ulay = set(smap[d]['layer'] for d in smap if d.startswith('U'))
print('U layers:', ulay)
for pre in ('Q', 'R', 'RP'):
    ds = [d for d in smap if d.startswith(pre) and (pre == 'RP' or not d.startswith('RP'))]
    xs = sorted(set(round(smap[d]['x'], 1) for d in ds))
    ys = [smap[d]['y'] for d in ds]
    print('%-3s n=%2d x=%s y=[%.0f,%.0f] layers=%s' %
          (pre, len(ds), xs, min(ys), max(ys), set(smap[d]['layer'] for d in ds)))
# rightmost U pad outer edge
mx = -1e9; mxdes = ''
for d in smap:
    if not d.startswith('U'): continue
    for p in smap[d]['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        if p['x'] + r > mx:
            mx = p['x'] + r; mxdes = d
print('rightmost U pad outer x = %.2f (%s); R band x=3410 -> clearance %.2f mil' % (mx, mxdes, 3410 - mx))
print('U bodies fully on front layer (1); backside band is layer 2 -> no same-layer overlap')

print('\n=== 6. column order vs ideal-y ===')
# reuse pin_deviation net_y logic
skip = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()
j = smap[[d for d in smap if d.startswith('J')][0]]
ny = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in skip: ny[p['net']].append(p['y'])
ny = {n: sum(v)/len(v) for n, v in ny.items()}
for x in sorted(cols):
    seq = sorted(cols[x], key=lambda d: -smap[d]['y'])
    ideals = []
    for d in seq:
        ns = set(p['net'] for p in smap[d]['pins'] if p['net'] in ny)
        ideals.append(sum(ny[n] for n in ns)/len(ns) if ns else None)
    ok = all(ideals[i] >= ideals[i+1] for i in range(len(ideals)-1) if ideals[i] is not None and ideals[i+1] is not None)
    print('col x=%d order=%s ideals=%s sorted_OK=%s' % (x, seq, [None if v is None else round(v) for v in ideals], ok))
