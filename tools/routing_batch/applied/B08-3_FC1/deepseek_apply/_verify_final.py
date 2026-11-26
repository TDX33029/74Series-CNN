#!/usr/bin/env python3
"""Independent verification of B08-3_FC1 deepseek application (read-only)."""
import collections
import hashlib
import json
import os

BASE = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B08-3_FC1\deepseek_apply'
BOARDDIR = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\applied\B08-3_FC1'
PLAN = r'D:\Document\tempPrj\74Series-CNN\tools\routing_batch\plans\B08-3_FC1\frozen\deepseek_plan_FROZEN.json'
BEFORE = os.path.join(BASE, '_before.json')
BEFORE_DRC = os.path.join(BASE, '_before_drc.json')
FINAL = os.path.join(BOARDDIR, 'B08-3_FC1_final.json')
FINAL_DRC = os.path.join(BOARDDIR, 'B08-3_FC1_final_drc.json')
FINAL_DRC2 = os.path.join(BASE, '_final_drc_run2.json')
POWER = ('GND', '+5V', '+VLED')


def load(p):
    return json.load(open(p, encoding='utf-8'))


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def sig_rows(d):
    return [r for r in d['violations'] if r['rule'] == 'Connection Error'
            and not any(p in (r.get('net') or '') for p in POWER)]


def clr(d):
    return [r for r in d['violations'] if r['rule'] != 'Connection Error']


b = load(BEFORE)
a = load(FINAL)
bd = load(BEFORE_DRC)
fd = load(FINAL_DRC)
fd2 = load(FINAL_DRC2)
plan = load(PLAN)
pnet = {n['net']: (len(n['lines']), len(n['vias'])) for n in plan}

print('== dumps ==')
print('before sha256', hashlib.sha256(open(BEFORE, 'rb').read()).hexdigest())
print('final  sha256', hashlib.sha256(open(FINAL, 'rb').read()).hexdigest())
print('final semanticSha256', a.get('semanticSha256'), 'identityVerified', a['capture'].get('identityVerified'),
      'staleRisk', a['capture'].get('staleRisk'))

print('\n== fixed objects (before -> final) ==')
for label, x, y in [('components', b['components'], a['components']), ('outline', b['outline'], a['outline']),
                    ('silk', b['silk'], a['silk']), ('rules', b['rules'], a['rules'])]:
    print('%-11s %s MATCH' % (label, h(x)) if h(x) == h(y) else '%-11s DIFF %s %s' % (label, h(x), h(y)))
print('copperLayers %s -> %s' % (b['copperLayers'], a['copperLayers']))
for p in ('J', 'LED', 'Q', 'R', 'RP'):
    n = sum(1 for c in a['components'] if c['designator'].startswith(p))
    print('  prefix %-4s count %d' % (p, n))


def ckey(c):
    return [(p['padNumber'], p.get('net'), round(p['x'], 4), round(p['y'], 4), p['layer']) for p in c['pads']]


fb = {c['designator']: (c['x'], c['y'], c['rotation'], c['layer'], ckey(c)) for c in b['components']}
fa = {c['designator']: (c['x'], c['y'], c['rotation'], c['layer'], ckey(c)) for c in a['components']}
print('component/pad diffs:', [k for k in set(fb) | set(fa) if fb.get(k) != fa.get(k)])

bl = collections.Counter(r['net'] for r in b['copper']['lines'])
bv = collections.Counter(v['net'] for v in b['copper']['vias'])
al = collections.Counter(r['net'] for r in a['copper']['lines'])
av = collections.Counter(v['net'] for v in a['copper']['vias'])
print('\n== copper ==')
print('total lines %d -> %d, vias %d -> %d' % (sum(bl.values()), sum(al.values()), sum(bv.values()), sum(av.values())))
print('pours %d->%d fills %d->%d regions %d->%d arcs %d->%d' % (
    len(b['copper']['pours']), len(a['copper']['pours']), len(b['copper']['fills']), len(a['copper']['fills']),
    len(b['copper']['regions']), len(a['copper']['regions']), len(b['copper']['arcs']), len(a['copper']['arcs'])))
applied, skipped, mismatch = [], [], []
for n, (el, ev) in pnet.items():
    if al[n] == el and av[n] == ev:
        applied.append(n)
    elif al[n] == 0 and av[n] == 0:
        skipped.append(n)
    else:
        mismatch.append((n, al[n], el, av[n], ev))
print('applied %d skipped %d mismatch %s' % (len(applied), len(skipped), mismatch))
print('skipped:', skipped)
print('created on applied nets: lines %d (plan %d), vias %d (plan %d)' % (
    sum(al[n] - bl[n] for n in applied), sum(pnet[n][0] for n in applied),
    sum(av[n] - bv[n] for n in applied), sum(pnet[n][1] for n in applied)))
changed = [n for n in set(bl) | set(al) | set(bv) | set(av) if n not in pnet and (bl[n] != al[n] or bv[n] != av[n])]
print('non-plan nets changed:', changed)
for p in POWER:
    print('power %-5s lines %d->%d vias %d->%d' % (p, bl[p], al[p], bv[p], av[p]))

print('\n== DRC ==')
for tag, d in (('before', bd), ('final', fd), ('final_run2', fd2)):
    print('%-11s passed=%s total=%s counts=%s signal_points=%d signal_nets=%d clearance=%d' % (
        tag, d.get('passed'), d['total'], d['counts'], len(sig_rows(d)),
        len(set(r['net'] for r in sig_rows(d))), len(clr(d))))
pcombo = collections.Counter(r.get('net') for r in fd2['violations'] if r.get('objType') == 'Teardrop')
print('final teardrop connection rows:', sum(pcombo.values()), dict(pcombo))
print('run1 vs run2 identical violation multiset:',
      collections.Counter((r['rule'], r['objType'], r['net'], r['x'], r['y'], r['message']) for r in fd['violations']) ==
      collections.Counter((r['rule'], r['objType'], r['net'], r['x'], r['y'], r['message']) for r in fd2['violations']))
bs = collections.Counter(r['net'] for r in sig_rows(bd))
fs = collections.Counter(r['net'] for r in sig_rows(fd))
print('signal points %d -> %d (%+d), nets %d -> %d' % (sum(bs.values()), sum(fs.values()),
                                                       sum(fs.values()) - sum(bs.values()), len(bs), len(fs)))
skip = {'/B08_S09_FC1/FC_MEM_STAT_NWE', '/B08_S09_FC1/FC_P1_15'}
print('excluding skipped nets: points %d, nets %d' % (
    sum(v for n, v in fs.items() if n not in skip), len([n for n in fs if n not in skip])))
print('skipped-net residual:', {n: fs[n] for n in skip})
print('kept applied nets with residual:', [n for n in applied if fs[n]])
print('nets that got WORSE (excluding skipped):',
      {n: (bs[n], fs[n]) for n in set(bs) | set(fs) if n not in skip and fs[n] > bs[n]})
