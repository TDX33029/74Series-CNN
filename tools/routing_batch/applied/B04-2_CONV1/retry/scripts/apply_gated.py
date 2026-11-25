#!/usr/bin/env python3
"""Apply a routing plan in chunks with a mandatory save -> DRC gate per chunk.

Each chunk: plan-apply -> save -> DRC (fresh) -> compare Clearance count with
the previous accepted state. A chunk that raises Clearance count is reported
and the loop STOPS immediately (the caller then rips up that chunk's nets).

Usage:
  python -I apply_gated.py --plan plan.json --workdir dir --chunk-size 40 \
      --start 0 --tag stage1 [--window <uuid>] [--expect-clearance 151]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

PROJ = '74CNN-BRD'
DOC = '1595c28f09776867'
PROJ_UUID = '86c1d8c59be2462ebb49fab075a5c297'
LAYER_MAP = '0=1,1=2,2=15,3=16,4=17,5=18'
POWER = {'GND', '+5V', '+VLED', 'VLED'}


def run(cmd, timeout=1800):
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=timeout, shell=False)
    return p, time.time() - t0


def jparse(text):
    i = text.find('{')
    if i < 0:
        return None
    try:
        return json.loads(text[i:])
    except Exception:
        return None


def signal_stats(drc):
    ce = [v for v in drc['violations'] if v['rule'] == 'Connection Error']
    nets = {}
    for v in ce:
        n = v['net']
        nets[n] = nets.get(n, 0) + 1
    sig = {n: c for n, c in nets.items() if n not in POWER}
    return {
        'clearance': drc['counts'].get('Clearance Error', 0),
        'connection': drc['counts'].get('Connection Error', 0),
        'signal_points': sum(sig.values()),
        'signal_nets': len(sig),
        'power_points': sum(c for n, c in nets.items() if n in POWER),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', required=True)
    ap.add_argument('--workdir', required=True)
    ap.add_argument('--chunk-size', type=int, default=40)
    ap.add_argument('--start', type=int, default=0)
    ap.add_argument('--tag', default='stage')
    ap.add_argument('--window', default='82798c43-57a2-405b-922c-949f14824c55')
    ap.add_argument('--expect-clearance', type=int, default=-1)
    args = ap.parse_args()

    W = args.window
    plan = json.load(open(args.plan, encoding='utf-8'))
    n = len(plan)
    chunks = [(i, plan[i:i + args.chunk_size])
              for i in range(args.start, n, args.chunk_size)]
    print('plan %d nets, %d chunks (size %d), start=%d'
          % (n, len(chunks), args.chunk_size, args.start), flush=True)

    state = {'clearance': args.expect_clearance}
    results = []

    for ci, (off, ch) in enumerate(chunks):
        tag = '%s_%03d' % (args.tag, off)
        cpath = os.path.join(args.workdir, 'chunk_%s.json' % tag)
        json.dump(ch, open(cpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        nets = [e['net'] for e in ch]
        lines = sum(len(e['lines']) for e in ch)
        vias = sum(len(e.get('vias') or []) for e in ch)
        print('\n[%d/%d] %s  nets=%d lines=%d vias=%d'
              % (ci + 1, len(chunks), tag, len(ch), lines, vias), flush=True)

        # ---- dry run first (cheap sanity) ----
        p, dt = run(['easyeda', 'pcb', 'plan-apply', '--plan', cpath,
                     '--project-uuid', PROJ_UUID, '--layer-map', LAYER_MAP,
                     '--project', PROJ, '--doc', DOC, '--window', W, '--dry-run'])
        d = jparse(p.stdout or '')
        if not d or not d.get('ok'):
            print('  DRY-RUN FAILED rc=%d\n%s' % (p.returncode, (p.stdout or '')[-1500:]), flush=True)
            return 2
        print('  dry-run ok lines=%s vias=%s otherNetsIntact=%s'
              % (d.get('linesCreated'), d.get('viasCreated'), d.get('otherNetsIntact')), flush=True)

        # ---- apply ----
        logp = os.path.join(args.workdir, 'apply_%s.log' % tag)
        p, dt = run(['easyeda', 'pcb', 'plan-apply', '--plan', cpath,
                     '--project-uuid', PROJ_UUID, '--layer-map', LAYER_MAP,
                     '--project', PROJ, '--doc', DOC, '--window', W, '--passes', '3'])
        open(logp, 'w', encoding='utf-8').write(p.stdout or '')
        d = jparse(p.stdout or '')
        ok = bool(d and d.get('ok') and d.get('reconciled') and d.get('otherNetsIntact'))
        print('  apply ok=%s reconciled=%s lines=%s vias=%s passes=%s %.0fs'
              % (d.get('ok') if d else '?', d.get('reconciled') if d else '?',
                 d.get('linesCreated') if d else '?', d.get('viasCreated') if d else '?',
                 d.get('passes') if d else '?', dt), flush=True)
        if not ok:
            print('  APPLY FAILED rc=%d\n%s' % (p.returncode, (p.stdout or '')[-2500:]), flush=True)
            return 3

        # ---- save ----
        p, _ = run(['easyeda', 'pcb', 'save', '--project', PROJ, '--doc', DOC,
                    '--window', W])
        sd = jparse(p.stdout or '')
        if not (sd and sd.get('saved')):
            print('  SAVE FAILED\n%s' % (p.stdout or '')[-1200:], flush=True)
            return 4

        # ---- DRC gate ----
        p, dt = run(['easyeda', 'pcb', 'drc', '--json', '--timeout', '300',
                     '--project', PROJ, '--doc', DOC, '--window', W], timeout=400)
        drc = jparse(p.stdout or '')
        if not drc or 'violations' not in drc:
            print('  DRC FAILED\n%s' % (p.stdout or '')[-1500:], flush=True)
            return 5
        drcpath = os.path.join(args.workdir, 'drc_%s.json' % tag)
        json.dump(drc, open(drcpath, 'w', encoding='utf-8'), ensure_ascii=False)
        st = signal_stats(drc)
        st['tag'] = tag
        st['offset'] = off
        st['nets'] = nets
        st['lines'] = d.get('linesCreated')
        st['vias'] = d.get('viasCreated')
        results.append(st)
        print('  DRC clearance=%d connection=%d signal_pts=%d(%d nets) power=%d  %.0fs'
              % (st['clearance'], st['connection'], st['signal_points'],
                 st['signal_nets'], st['power_points'], dt), flush=True)

        if state['clearance'] >= 0 and st['clearance'] > state['clearance']:
            print('  GATE FAILED: clearance %d -> %d (increase!). STOP.'
                  % (state['clearance'], st['clearance']), flush=True)
            json.dump(results, open(os.path.join(args.workdir, 'gate_%s.json' % args.tag),
                                    'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 6
        state['clearance'] = st['clearance']
        print('  GATE PASS (clearance %d, signal %d)' % (st['clearance'], st['signal_points']),
              flush=True)

        json.dump(results, open(os.path.join(args.workdir, 'gate_%s.json' % args.tag),
                               'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('\nALL CHUNKS PASSED', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
