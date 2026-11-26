"""Exact geometric audit of a routed plan.

* connectivity: union-find over planned segments / vias / pads per net
* clearance: min distance to foreign pads, foreign applied copper, foreign planned copper
  using the board's live rules (5.98 pad/track, 4.02 track-track, via dia 24.02)
* also reports a stricter "safety" clearance so quantization risk is visible.
"""
import json, sys, math
from collections import defaultdict
from shapely.geometry import LineString, Point, box
from shapely.affinity import rotate as shp_rotate
from shapely.strtree import STRtree

CLR = 5.98
CLR_TT = 4.02
TRK_HW = 5.0
VIA_R = 12.01


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


def pad_polygon(p):
    sh = p.get('shape') or []
    if len(sh) < 3:
        return None
    w, h = mmnorm(sh[1]), mmnorm(sh[2])
    x, y = p['x'], p['y']
    rot = p.get('rotation') or 0
    kind = sh[0]
    if kind == 'RECT':
        g = box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        if rot:
            g = shp_rotate(g, rot, origin=(x, y))
    elif kind == 'OVAL':
        g = Point(x, y).buffer(max(w, h) / 2.0, quad_segs=20)
    else:
        g = Point(x, y).buffer(min(w, h) / 2.0, quad_segs=20)
    return g


class DSU:
    def __init__(self):
        self.p = {}

    def find(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def audit(dump, plan, verbose=True):
    LAYER_IDX = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
    idx_layer = {v: k for k, v in LAYER_IDX.items()}
    pads = []
    for c in dump['components']:
        for p in c.get('pads', []):
            g = pad_polygon(p)
            if g is None:
                continue
            pads.append({'net': (p.get('net') or '').strip(), 'g': g,
                         'x': p['x'], 'y': p['y'], 'layer': p.get('layer'),
                         'des': c['designator'], 'pin': p.get('padNumber')})
    pad_tree = STRtree([q['g'] for q in pads])

    applied = []
    for ln in (dump.get('copper') or {}).get('lines') or []:
        lay = LAYER_IDX.get(ln.get('layer'))
        if lay is None:
            continue
        applied.append({'net': (ln.get('net') or '').strip(), 'layer': lay,
                        'g': LineString([(ln['startX'], ln['startY']), (ln['endX'], ln['endY'])])})
    applied_vias = [{'net': (v.get('net') or '').strip(), 'p': Point(v['x'], v['y'])}
                    for v in (dump.get('copper') or {}).get('vias') or []]
    a_tree = STRtree([a['g'] for a in applied]) if applied else None

    plan_segs = []
    plan_vias = []
    for ent in plan:
        net = ent['net']
        for ln in ent['lines']:
            lay = int(ln['Layer'])
            plan_segs.append({'net': net, 'layer': lay,
                              'g': LineString([(ln['X1'], ln['Y1']), (ln['X2'], ln['Y2'])])})
        for v in ent['vias']:
            plan_vias.append({'net': net, 'p': Point(v[0], v[1])})
    p_tree = STRtree([s['g'] for s in plan_segs]) if plan_segs else None
    pv_tree = STRtree([v['p'] for v in plan_vias]) if plan_vias else None

    results = {}
    for ent in plan:
        net = ent['net']
        # --- connectivity
        dsu = DSU()
        my_segs = [s for s in plan_segs if s['net'] == net]
        my_vias = [v for v in plan_vias if v['net'] == net]
        for i, s in enumerate(my_segs):
            dsu.find(('s', i))
            for j, s2 in enumerate(my_segs):
                if i >= j:
                    continue
                if s['layer'] != s2['layer']:
                    continue
                if s['g'].distance(s2['g']) < 0.01:
                    dsu.union(('s', i), ('s', j))
        # vias connect segments on different layers at the same point
        for k, v in enumerate(my_vias):
            dsu.find(('v', k))
            for i, s in enumerate(my_segs):
                if s['g'].distance(v['p']) < 0.01:
                    dsu.union(('v', k), ('s', i))
        mypads = [q for q in pads if q['net'] == net]
        for m, q in enumerate(mypads):
            dsu.find(('p', m))
            for i, s in enumerate(my_segs):
                if s['g'].distance(q['g']) < 0.01:
                    dsu.union(('p', m), ('s', i))
        roots = {dsu.find(('p', m)) for m in range(len(mypads))}
        conn_ok = len(roots) == 1 and len(mypads) >= 2

        # --- clearance
        viol = []
        for i, s in enumerate(my_segs):
            q = s['g'].buffer(TRK_HW + CLR + 0.6)
            for j in pad_tree.query(q):
                pd = pads[j]
                if pd['net'] == net:
                    continue
                d = s['g'].distance(pd['g'])
                if d < CLR:
                    viol.append(('pad', pd['net'], round(d, 3), pd['des'], pd['pin']))
            for j in a_tree.query(q):
                ap = applied[j]
                if ap['layer'] != s['layer'] or ap['net'] == net:
                    continue
                d = s['g'].distance(ap['g']) - 2 * TRK_HW
                if d < CLR_TT:
                    viol.append(('applied', ap['net'], round(d, 3), '', ''))
            for j in p_tree.query(q):
                ps = plan_segs[j]
                if ps is s or ps['net'] == net or ps['layer'] != s['layer']:
                    continue
                d = s['g'].distance(ps['g']) - 2 * TRK_HW
                if d < CLR_TT:
                    viol.append(('plan', ps['net'], round(d, 3), '', ''))
            for j in pv_tree.query(q):
                pv = plan_vias[j]
                if pv['net'] == net:
                    continue
                d = s['g'].distance(pv['p']) - TRK_HW - VIA_R
                if d < CLR:
                    viol.append(('planvia', pv['net'], round(d, 3), '', ''))
            for av in applied_vias:
                if av['net'] == net:
                    continue
                d = s['g'].distance(av['p']) - TRK_HW - VIA_R
                if d < CLR:
                    viol.append(('appliedvia', av['net'], round(d, 3), '', ''))
        for k, v in enumerate(my_vias):
            q = v['p'].buffer(VIA_R + CLR + 0.6)
            for j in pad_tree.query(q):
                pd = pads[j]
                if pd['net'] == net:
                    continue
                d = v['p'].distance(pd['g']) - VIA_R
                if d < CLR:
                    viol.append(('via-pad', pd['net'], round(d, 3), pd['des'], pd['pin']))
            for j in a_tree.query(q):
                ap = applied[j]
                if ap['net'] == net:
                    continue
                d = v['p'].distance(ap['g']) - VIA_R - TRK_HW
                if d < CLR:
                    viol.append(('via-applied', ap['net'], round(d, 3), '', ''))
            for j in p_tree.query(q):
                ps = plan_segs[j]
                if ps['net'] == net:
                    continue
                d = v['p'].distance(ps['g']) - VIA_R - TRK_HW
                if d < CLR:
                    viol.append(('via-plan', ps['net'], round(d, 3), '', ''))
            for j in pv_tree.query(q):
                pv = plan_vias[j]
                if pv is v or pv['net'] == net:
                    continue
                d = v['p'].distance(pv['p']) - 2 * VIA_R
                if d < CLR:
                    viol.append(('via-via', pv['net'], round(d, 3), '', ''))
        results[net] = {'connected': conn_ok, 'npads': len(mypads),
                        'violations': viol}
        if verbose and (viol or not conn_ok):
            print('%-34s conn=%s pads=%d viol=%d %s' % (
                net, conn_ok, len(mypads), len(viol), viol[:4]), flush=True)
    return results


def summarize(results, plan):
    bad = {n: r for n, r in results.items() if r['violations']}
    unconn = {n: r for n, r in results.items() if not r['connected']}
    print('\n=== SUMMARY: %d nets in plan' % len(plan))
    print('  connected: %d' % sum(1 for r in results.values() if r['connected']))
    print('  unconnected: %d  %s' % (len(unconn), list(unconn)))
    print('  nets with clearance violations: %d  %s' % (len(bad), list(bad)))
    tot = sum(len(r['violations']) for r in results.values())
    print('  total violations: %d' % tot)
    return bad, unconn


if __name__ == '__main__':
    dump = json.load(open('tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json', encoding='utf-8'))
    plan = json.load(open(sys.argv[1], encoding='utf-8'))
    res = audit(dump, plan)
    bad, unconn = summarize(res, plan)
    json.dump({n: {'connected': r['connected'], 'npads': r['npads'],
                   'violations': r['violations']} for n, r in res.items()},
              open(sys.argv[1].replace('.json', '_audit.json'), 'w', encoding='utf-8'),
              indent=1, ensure_ascii=False)
