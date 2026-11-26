#!/usr/bin/env python3
"""Route every target net alone (seeded copper only) to separate real geometric
infeasibility from congestion/ordering failures. Offline only."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from router5 import Router

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'


def main():
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned']
    out = {}
    for net in targets:
        r = Router(dump, verbose=False)
        t0 = time.time()
        ok, why, st = r.route_net(net, max_states=4000000, hw=1.2, via_cost=140.0)
        out[net] = {'ok': ok, 'why': why, 'states': st,
                    'seconds': round(time.time() - t0, 2),
                    'lines': len((r.plan.get(net) or {}).get('lines', [])),
                    'vias': len((r.plan.get(net) or {}).get('vias', []))}
        print('%-38s %-4s %-14s st=%8d %5.1fs %s' %
              (net.replace('/B08_S09_FC1/', ''), 'OK' if ok else 'FAIL', why, st,
               time.time() - t0,
               '' if ok else ''), flush=True)
        json.dump(out, open(ROOT + '/tools/routing_batch/deepseek_b08_3/alone.json', 'w',
                            encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(out, open(ROOT + '/tools/routing_batch/deepseek_b08_3/alone.json', 'w',
                        encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(out, open(ROOT + '/tools/routing_batch/deepseek_b08_3/alone.json', 'w',
                        encoding='utf-8'), ensure_ascii=False, indent=1)
    ok = [n for n, v in out.items() if v['ok']]
    print('\nalone: %d/%d feasible' % (len(ok), len(out)))


if __name__ == '__main__':
    main()
