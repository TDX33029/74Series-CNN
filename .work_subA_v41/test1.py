#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, time, sys, math
sys.path.insert(0, '.work_subA_v41')
import astar

t0 = time.time()
pads = astar.load_pads()
M = astar.Maps(pads)
print('maps built %.1fs' % (time.time() - t0))

S = json.load(open('.work_conn_20261213/plan/signal_nets_new.json', encoding='utf-8'))
V = json.load(open('.work_conn_20261213/plan/plan_final_v28.json', encoding='utf-8'))
POWER = {'GND', '+5V', '+VLED'}
failed = [e['net'] for e in V if e['failed'] and e['net'] in S and len(S[e['net']]) >= 2]

# pad index by (conn,pin)
byk = {}
for p in pads:
    byk[(p["ds"], p["pin"])] = p

def net_pads(net):
    out = []
    for e in S[net]:
        p = byk.get((e['conn'], str(int(e['pin']))))
        if p is None:
            raise SystemExit('pad missing %s %s' % (net, e))
        out.append(p)
    return out

def span(net):
    ps = net_pads(net)
    return max(p['x'] for p in ps) - min(p['x'] for p in ps)

nets = sorted(failed, key=span)
print('failed target nets', len(failed))
for n in nets[:8]:
    print('  %6.0f  %s  pads=%d' % (span(n), n, len(S[n])))

# test first
net = nets[0]
ps = net_pads(net)
print('test net', net, 'pads', [(p['ds'], p['pin'], p['x'], p['y']) for p in ps])
tb, vb = M.for_net(ps)
log = {}
t1 = time.time()
res = astar.astar(tb, vb, ps[0], ps[1], log=log)
print('route', 'OK' if res else 'FAIL', 'time %.1fs' % (time.time() - t1), log)
if res:
    lines, vias = res
    print(' lines', len(lines), 'vias', len(vias))
    for ln in lines[:10]:
        print('  ', ln)
    plan = [{'net': net, 'width': 6, 'lines': lines, 'vias': vias, 'failed': False},
            {'net': 'PLACEHOLDER', 'width': 6, 'lines': [], 'vias': [], 'failed': True}]
    json.dump(plan, open('.work_subA_v41/test_one.json', 'w'), ensure_ascii=False)
