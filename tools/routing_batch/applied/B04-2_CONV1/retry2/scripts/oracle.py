#!/usr/bin/env python3
"""Full-board pad-pair clearance oracle using validated pmodel.
Validates predicted violation set against the DRC JSON."""
import json, sys, math
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import geom, gap_mil

THR = 5.984   # DRC rule 0.152mm
MIL2MM = 0.0254

def pads_of(dump):
    out = []
    for c in dump['components']:
        for p in c.get('pads') or []:
            g = geom(p)
            out.append(dict(pid=p['primitiveId'], des=c['designator'], net=p.get('net') or '',
                            num=p['padNumber'], g=g,
                            x=p['x'], y=p['y'], r=max(g[3], g[4]) if g[0]=='rect' else max(g[3], g[4])+2*g[5]))
    return out

def sweep(pads, thr=THR):
    """return list of (desA,pA,desB,pB,gap) violating thr; skips same-net."""
    # grid buckets by x
    pads = sorted(pads, key=lambda a: a['x'])
    res = []
    n = len(pads)
    for i in range(n):
        a = pads[i]
        ax, ay, ar = a['x'], a['y'], a['r']
        for j in range(i+1, n):
            b = pads[j]
            if b['x'] - a['x'] > (a['r'] + b['r'] + thr + 2):
                break
            if abs(b['y'] - a['y']) > (a['r'] + b['r'] + thr + 2):
                continue
            if a['net'] and a['net'] == b['net']:
                continue
            # cheap circle reject
            if math.hypot(a['x']-b['x'], a['y']-b['y']) > (a['r']+b['r']+thr+2):
                continue
            g = gap_mil_from_geom(a['g'], b['g'])
            if g < thr:
                res.append((a, b, g))
    return res

def gap_mil_from_geom(ga, gb):
    import types
    class P(dict):
        pass
    def mk(gg):
        if gg[0] == 'rect':
            return {'width': gg[3], 'height': gg[4], 'x': gg[1], 'y': gg[2], 'shape': ['RECT']}
        return {'width': 2*gg[5] + gg[3], 'height': 2*gg[5] + gg[4], 'x': gg[1], 'y': gg[2], 'shape': ['OVAL']}
    return gap_mil(mk(ga), mk(gb))

if __name__ == '__main__':
    dump = json.load(open(sys.argv[1], encoding='utf-8'))
    pads = pads_of(dump)
    print('pads: %d' % len(pads))
    viol = sweep(pads)
    print('predicted violating pad pairs (<%.3f mil): %d' % (THR, len(viol)))
    if len(sys.argv) > 2:
        drc = json.load(open(sys.argv[2], encoding='utf-8'))
        reported = [v for v in drc['violations'] if v['rule'] == 'Clearance Error']
        print('DRC reported clearance: %d' % len(reported))
        rep_ids = set()
        for v in reported:
            rep_ids.add(tuple(sorted(v['objs'])))
        pred_ids = set(tuple(sorted((a['pid'], b['pid']))) for a, b, g in viol)
        print('pred-only: %d ; drc-only: %d ; both: %d' % (
            len(pred_ids - rep_ids), len(rep_ids - pred_ids), len(pred_ids & rep_ids)))
        for t in list(pred_ids - rep_ids)[:5]:
            print('  pred-only', t)
        for t in list(rep_ids - pred_ids)[:5]:
            print('  drc-only', t)
