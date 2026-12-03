#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Restore J20901 on B10A-3 after `pcb import-changes` scrambled it.

pre-import: rot=90, bbox centre (107.5, 1614.2), pads x[55,155] y[64.2,3164.2]
after import: rot=0, bbox centre (1608.3, -319.0) -> entirely below the board.
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PROJ = '5e8116b7091c4a7cbbeb685238d0ff3b'
PCB = 'b3e6eeccfc3d7564'
OUT = 'work/B10A-3'
TGT = (107.5, 1614.17)      # bbox centre of the pre-import placement
PRE = '.work_b05r_route_20261202/backup_pre_rework_20261203/B10A-3_pre_import.json'


def live_win():
    sys.path.insert(0, BASE)
    from win import live_window
    return live_window()


def run(args, out=None, timeout=900, retries=3):
    txt = ''
    for i in range(retries):
        w = live_win()
        a = ['easyeda'] + args + ['--window', w]
        try:
            r = subprocess.run(a, capture_output=True, text=True, encoding='utf-8',
                               errors='replace', env=ENV, timeout=timeout)
            rc, so, se = r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired as e:
            rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
        txt = so + ('\n' + se if se.strip() else '')
        if out:
            open(out, 'w', encoding='utf-8').write(txt)
        if rc == 0:
            return rc, txt
        print('   retry', i + 1, txt.strip().splitlines()[-1][:110] if txt.strip() else '',
              flush=True)
        time.sleep(5)
    return 1, txt


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    common = ['--project', PROJ, '--doc', PCB]
    print('project open', run(['project', 'open', '--project-uuid', PROJ,
                               '--allow-discard-unsaved', '--skip-version-check'],
                              timeout=300)[0], flush=True)
    print('doc open', run(['doc', 'open', PCB, '--project', PROJ], timeout=300)[0], flush=True)
    run(['pcb', 'list', '--include-bbox'] + common, out=OUT + '/fix_list_before.json')
    lst = jl(OUT + '/fix_list_before.json')
    comps = lst.get('result', lst).get('components') or lst.get('components') or []
    c = next((x for x in comps if (x.get('designator') or x.get('des')) == 'J20901'), None)
    if not c:
        print('FAIL J20901 not found', flush=True)
        return 1
    pid = c.get('primitiveId') or c.get('id')
    print('J20901 pid', pid, 'layer', c.get('layer'), flush=True)

    rc, txt = run(['pcb', 'modify', '--id', pid, '--patch', json.dumps({'rotation': 90})]
                  + common, out=OUT + '/fix_rot.json')
    print('rotation->90 rc', rc, flush=True)
    rc, txt = run(['pcb', 'modify', '--id', pid, '--center',
                   '--x', f'{TGT[0]:.4f}', '--y', f'{TGT[1]:.4f}'] + common,
                  out=OUT + '/fix_center.json')
    print('center rc', rc, flush=True)
    run(['pcb', 'save'] + common, out=OUT + '/fix_save.txt')
    print('save+reload', run(['doc', 'reload'] + common, timeout=900,
                             out=OUT + '/fix_reload.txt')[0], flush=True)
    run(['doc', 'open', PCB, '--project', PROJ], timeout=300)
    run(['pcb', 'dump'] + common, out=OUT + '/fix_dump_after.json', timeout=1200)
    d = jl(OUT + '/fix_dump_after.json')
    dc = {x['designator']: x for x in d['components']}
    j = dc['J20901']
    bb = j['bbox']
    cx, cy = (bb['minX'] + bb['maxX']) / 2, (bb['minY'] + bb['maxY']) / 2
    print(f'after: rot={j.get("rotation")} bboxC=({cx:.3f},{cy:.3f}) '
          f'bbox={bb}', flush=True)
    pre = {x['designator']: x for x in jl(PRE)['components']}['J20901']
    pk = sorted((round(p['x'], 2), round(p['y'], 2)) for p in pre['pads'])
    nk = sorted((round(p['x'], 2), round(p['y'], 2)) for p in j['pads'])
    same = len(set(pk) & set(nk))
    worst = max(min(abs(x - u) + abs(y - v) for u, v in nk) for x, y in pk) if pk else 1e9
    ok = (int(j.get('rotation')) == 90 and abs(cx - TGT[0]) <= 2 and abs(cy - TGT[1]) <= 2
          and same == 64)
    print(f'pads vs pre-import: {same}/64 worst L1 {worst:.3f} mil -> '
          f'{"OK" if ok else "FAIL"}', flush=True)
    # board containment
    inside = bb['minX'] >= 0 and bb['minY'] >= 0 and bb['maxX'] <= 3937.008 and bb['maxY'] <= 3228.3465
    print('inside board:', inside, flush=True)
    return 0 if (ok and inside) else 2


if __name__ == '__main__':
    sys.path.insert(0, BASE)
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='fix-j20901'):
        sys.exit(main())
