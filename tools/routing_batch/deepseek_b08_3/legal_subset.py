#!/usr/bin/env python3
"""Extract a provably legal subset from a candidate plan (offline, no EDA).

The candidate may contain inter-net overlaps (it was produced in soft mode).
This tool keeps only nets that are pairwise legal, using the exact analytic
verifier, and re-routes nothing:

  1. sort nets by (net pair conflict degree) ascending — nets that clash with
     nobody or with few others come first,
  2. accept a net only if it introduces zero clearance violations with the
     already accepted set, the 138 applied nets, foreign pads and the edge,
  3. drop rejected nets entirely (no partial copper).

The accepted set is guaranteed: every net's pads are joined by its own copper
and every copper pair satisfies the DRC rules (track-track 4.02,
general 5.98, copper-to-edge 10).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_plan
import verify5

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'


def log(*a, **kw):
    kw.pop('flush', None)
    print(*a, flush=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    plan = json.load(open(args.inp, encoding='utf-8'))
    entries = {e['net']: e for e in plan}
    log('candidate %d nets' % len(entries))

    # conflict degree against the whole candidate
    res_all = audit_plan.audit(dump, plan)
    degree = {}
    for x in res_all['clearance']:
        a, b = x[3], x[4]
        if a == 'OUTLINE' or b == 'OUTLINE':
            continue
        for n in (a, b):
            if n in entries:
                degree[n] = degree.get(n, 0) + 1
    order = sorted(entries, key=lambda n: (degree.get(n, 0), n))
    log('conflict degree: %d nets have 0, worst %d' %
        (sum(1 for n in entries if degree.get(n, 0) == 0),
         max(degree.values()) if degree else 0))

    accepted = []
    for net in order:
        trial = accepted + [net]
        sub = [entries[n] for n in trial]
        r = audit_plan.audit(dump, sub)
        if (r['clearance'] or r['connectivity_fail'] or r['pad_touch_fail']):
            continue
        accepted.append(net)

    log('accepted %d nets' % len(accepted))
    final = [entries[n] for n in accepted]
    final.sort(key=lambda e: e['net'])
    json.dump(final, open(args.out, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    r = audit_plan.audit(dump, final)
    log('FINAL AUDIT: ' + json.dumps(r['summary'], ensure_ascii=False))
    miss = [n for n in targets if n not in set(accepted)]
    log('not covered (%d): %s' % (len(miss),
                                  ','.join(n.replace('/B08_S09_FC1/', '') for n in miss)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
