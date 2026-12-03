#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Move the misplaced end-board connectors to the standard pair (doc 2026-12-03).

For each board: project open -> doc open -> backup dump -> layer patch ->
--center to the target bbox centre -> save/reload -> verify bbox + 60/60 pads.

usage: step1_move_conns.py <board_key> [--dry]
board keys: B05A-1 B07A-1 B08A-1 B10A-1 B09A-12
"""
import json, os, subprocess, sys, time, math

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
H_MIL = 3228.3465
TOP_L1_Y = 2993.0          # J1 on L1
TOP_L2_Y = 3052.762        # J2 on L2 (bbox centre)
BOT_L1_Y = 175.5845        # J3 on L1
BOT_L2_Y = 235.3464534     # J4 on L2

BOARDS = {
    'B05A-1': dict(proj='2a6c04d9a5634c1a9af943051daac1b3', pcb='65990a1f5e3909e3',
                   name='B05A-1_POOL1_PCB',
                   moves=[('J3', 1, 1968.0, BOT_L1_Y), ('J4', 2, 1968.0, BOT_L2_Y)],
                   pairs=[('J3', 'J4')]),
    'B07A-1': dict(proj='78a055e2e4a14292a593ca57aec5a066', pcb='90c8649c9e720602',
                   name='B07A-1_POOL2_PCB',
                   moves=[('J3', 1, 1968.0, BOT_L1_Y), ('J4', 2, 1968.0, BOT_L2_Y)],
                   pairs=[('J3', 'J4')]),
    'B08A-1': dict(proj='197637d5cdfa4d5cbfd230d61ead03b7', pcb='17506e5b22207bef',
                   name='B08A-1_FC1_PCB',
                   moves=[('J3', 1, 1968.0, BOT_L1_Y), ('J4', 2, 1968.0, BOT_L2_Y)],
                   pairs=[('J3', 'J4')]),
    'B10A-1': dict(proj='5e8116b7091c4a7cbbeb685238d0ff3b', pcb='1311d710476d2ca7',
                   name='B10A-1_ARGMAX_PCB',
                   moves=[('J3', 1, 1968.0, BOT_L1_Y), ('J4', 2, 1968.0, BOT_L2_Y)],
                   pairs=[('J3', 'J4')]),
    'B09A-12': dict(proj='dd45b3642e5d47e3ac763f4cfff3b711', pcb='b23c9915a72b7728',
                    name='B09A-12_FC2_PCB',
                    moves=[('J2', 2, 1968.0, TOP_L2_Y)],
                    pairs=[('J1', 'J2')]),
}

BACKUP = os.path.join(BASE, 'backup_pre_rework_20261203')


def run(args, out=None, timeout=900):
    t0 = time.time()
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        rc, so, se = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
    txt = so + ('\n' + se if se and se.strip() else '')
    if out:
        open(out, 'w', encoding='utf-8').write(txt)
    return rc, txt, time.time() - t0


def jl(path):
    s = open(path, encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json in ' + path)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    key = sys.argv[1]
    dry = '--dry' in sys.argv
    b = BOARDS[key]
    proj, pcb, name = b['proj'], b['pcb'], b['name']
    outdir = os.path.join(BASE, 'out', name)
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(BACKUP, exist_ok=True)
    sys.path.insert(0, BASE)
    from win import live_window
    win = live_window()
    print('  window', win, flush=True)
    common = ['--doc', pcb, '--project', proj, '--window', win]
    rec = {'board': key, 'pcb': pcb, 'moves': []}
    print(f'=== {key} {name} {pcb}', flush=True)

    rc, so, dt = run(['project', 'open', '--window', win, '--project-uuid', proj,
                      '--allow-discard-unsaved', '--skip-version-check'], timeout=300)
    print(f'  project open rc={rc} {dt:.0f}s', flush=True)
    if rc != 0:
        print('  FAIL project open:', so[-300:], flush=True)
        return 1
    rc, so, dt = run(['doc', 'open', pcb, '--project', proj, '--window', win], timeout=300)
    print(f'  doc open rc={rc} {dt:.0f}s', flush=True)
    if rc != 0:
        print('  FAIL doc open:', so[-300:], flush=True)
        return 1

    # 1) backup the untouched board
    bk = os.path.join(BACKUP, f'{name}.json')
    rc, so, dt = run(['pcb', 'dump', '--include-copper'] + common, out=bk, timeout=900)
    print(f'  backup dump rc={rc} {dt:.0f}s -> {bk}', flush=True)

    # 2) current geometry
    rc, so, dt = run(['pcb', 'list', '--include-bbox'] + common,
                     out=os.path.join(outdir, 'rework_list_before.json'))
    lst = jl(os.path.join(outdir, 'rework_list_before.json'))
    comps = lst.get('result', lst).get('components') or lst.get('components') or []
    bydes = {}
    for c in comps:
        d = c.get('designator') or c.get('des')
        if d:
            bydes[d] = c
    print('  connectors before:', flush=True)
    for des in ('J1', 'J2', 'J3', 'J4'):
        c = bydes.get(des)
        if not c:
            continue
        bb = c.get('bbox') or {}
        cx = (bb.get('minX', 0) + bb.get('maxX', 0)) / 2.0
        cy = (bb.get('minY', 0) + bb.get('maxY', 0)) / 2.0
        print(f'    {des} layer={c.get("layer")} bboxC=({cx:.3f},{cy:.3f})', flush=True)

    if dry:
        print('  (dry run: no writes)', flush=True)
        return 0

    # 3) patch layer, then --center (rotation/layer and centre must be separate calls)
    for des, layer, x, y in b['moves']:
        c = bydes.get(des)
        if not c:
            print(f'  FAIL {des} not found', flush=True)
            return 1
        pid = c.get('primitiveId') or c.get('id')
        cur_layer = int(c.get('layer') or 1)
        if cur_layer != layer:
            rc, so, dt = run(['pcb', 'modify', '--id', pid, '--patch',
                              json.dumps({'layer': 'top' if layer == 1 else 'bottom'})]
                             + common, out=os.path.join(outdir, f'rework_{des}_layer.json'))
            print(f'  {des} layer {cur_layer}->{layer} rc={rc} {dt:.0f}s', flush=True)
            if rc != 0:
                print('   tail:', so[-200:], flush=True)
        rc, so, dt = run(['pcb', 'modify', '--id', pid, '--center', '--x', f'{x:.4f}',
                          '--y', f'{y:.4f}'] + common,
                         out=os.path.join(outdir, f'rework_{des}_center.json'))
        print(f'  {des} center -> ({x:.4f},{y:.4f}) rc={rc} {dt:.0f}s', flush=True)
        if rc != 0:
            print('   tail:', so[-200:], flush=True)
        rec['moves'].append({'des': des, 'layer': layer, 'x': x, 'y': y, 'rc': rc})

    # 4) save + reload once, then verify from a fresh dump (K40: read back only after reload)
    run(['pcb', 'save'] + common, out=os.path.join(outdir, 'rework_save.txt'))
    rc, so, dt = run(['doc', 'reload'] + common, out=os.path.join(outdir, 'rework_reload.txt'),
                     timeout=600)
    print(f'  save+reload rc={rc} {dt:.0f}s', flush=True)
    rc, so, dt = run(['pcb', 'dump'] + common, out=os.path.join(outdir, 'rework_dump_after.json'),
                     timeout=900)
    dmp = jl(os.path.join(outdir, 'rework_dump_after.json'))
    dc = {c.get('designator'): c for c in (dmp.get('components') or [])}

    def bboxc(des):
        bb = (dc.get(des) or {}).get('bbox') or {}
        return ((bb.get('minX', 0) + bb.get('maxX', 0)) / 2.0,
                (bb.get('minY', 0) + bb.get('maxY', 0)) / 2.0)

    def pads(des):
        return sorted((round(p['x'], 2), round(p['y'], 2))
                      for p in ((dc.get(des) or {}).get('pads') or []))

    ok = True
    print('  connectors after:', flush=True)
    for des, layer, x, y in b['moves']:
        cx, cy = bboxc(des)
        cur_layer = int((dc.get(des) or {}).get('layer') or 1)
        dx, dy = abs(cx - x), abs(cy - y)
        good = dx <= 2.0 and dy <= 2.0 and cur_layer == layer
        ok &= good
        print(f'    {des} layer={cur_layer}(want {layer}) bboxC=({cx:.3f},{cy:.3f}) '
              f'dev=({dx:.3f},{dy:.3f}) {"OK" if good else "FAIL"}', flush=True)
    for a, c in b['pairs']:
        if a not in dc or c not in dc:
            print(f'    pair {a}/{c}: missing', flush=True)
            ok = False
            continue
        pa, pc = pads(a), pads(c)
        same = len(set(pa) & set(pc))
        worst = 0.0
        if pa and pc:
            worst = max(min(math.hypot(x - u, y - v) for u, v in pc) for x, y in pa)
        good = same == 60 and worst <= 0.05
        ok &= good
        print(f'    pair {a}∩{c}: pads {same}/60 maxdev {worst:.4f} mil '
              f'{"OK" if good else "FAIL"}', flush=True)
        rec.setdefault('pairs', []).append({'a': a, 'b': c, 'same': same, 'worst': worst})
    # mirror symmetry when the board actually carries a top+bottom pair
    if 'J1' in dc and 'J3' in dc:
        cy1 = sum(y for _, y in pads('J1')) / max(1, len(pads('J1')))
        cy3 = sum(y for _, y in pads('J3')) / max(1, len(pads('J3')))
        print(f'    J1/J3 pad centroid sum {cy1 + cy3:.3f} (want {H_MIL})', flush=True)
    rec['ok'] = ok
    json.dump(rec, open(os.path.join(outdir, 'rework_move_summary.json'), 'w',
                        encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  RESULT', 'PASS' if ok else 'FAIL', flush=True)
    return 0 if ok else 2


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='rework-move'):
        sys.exit(main())
