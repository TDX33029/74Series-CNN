#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keep N routing slots busy over a board list (offline only, never touches EDA).

Each board gets a fresh failed-net-first route (first_once.py), which is the
only thing that reliably improves a dense board: re-seeding a repair on existing
copper leaves the same nets blocked (K57).  Slots stay under 4 so the EDA writer
always has cores (K55).

usage: route_supervisor.py "B09A-3_FC2_PCB,B07A-4_POOL2_PCB" [--slots 4]
                            [--time 7200]
"""
import json, os, subprocess, sys, time

RES = 'work/first'
OUT = 'work/rtq'
MANIFEST = 'work/campaign_manifest.json'


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    todo = [x.strip() for x in sys.argv[1].split(',') if x.strip()]
    slots = int(sys.argv[sys.argv.index('--slots') + 1]) if '--slots' in sys.argv else 4
    sec = sys.argv[sys.argv.index('--time') + 1] if '--time' in sys.argv else '7200'
    os.makedirs(OUT, exist_ok=True)
    env = dict(os.environ, MSYS_NO_PATHCONV='1', EDA_WINDOW='')   # never used: offline
    env.pop('EDA_WINDOW')
    running = {}                       # board -> (proc, t0)
    rep = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'done': [], 'slots': slots}
    while todo or running:
        while todo and len(running) < slots:
            name = todo.pop(0)
            log = os.path.join(OUT, name + '.log')
            p = subprocess.Popen([sys.executable, '-u', 'work/first_once.py', '--one',
                                  MANIFEST, name, sec],
                                 stdout=open(log, 'w', encoding='utf-8'),
                                 stderr=subprocess.STDOUT, env=env)
            running[name] = (p, time.time())
            print('[%s] start %s (%d running)' % (time.strftime('%H:%M'), name,
                                                  len(running)), flush=True)
        time.sleep(20)
        for name, (p, t0) in list(running.items()):
            if p.poll() is None:
                continue
            res = '?'
            try:
                r = json.load(open(os.path.join(RES, name + '.result.json'), encoding='utf-8'))
                res = '%s (failed %s -> %s, errors %s)' % (
                    r.get('result'), r.get('failed_before'), r.get('failed_after'),
                    r.get('errors_after'))
            except Exception:
                pass
            print('[%s] done  %-18s %-6d s  %s' % (time.strftime('%H:%M'), name,
                                                   time.time() - t0, res), flush=True)
            rep['done'].append(dict(board=name, sec=round(time.time() - t0), result=res))
            json.dump(rep, open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            del running[name]
    print('all routes done', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
