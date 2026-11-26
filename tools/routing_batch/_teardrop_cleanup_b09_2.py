#!/usr/bin/env python3
"""Enumerate / delete the TearDrop polygon primitives that plan-apply auto-created.

Background: `easyeda pcb rip-up` deletes tracks+vias only. plan-apply makes the
editor auto-create TearDrop polygons at every track->pad entry, and those are NOT
removed by rip-up, are NOT in `pcb dump`, and show up in DRC as "Teardrop
disconnected from other objects of the same network".

This tool works strictly on the 55 rejected plan nets and only ever touches
primitives whose id is NOT in the baseline teardrop id set, so every teardrop that
existed before the DeepSeek attempt is left untouched.

Usage:
  python -I tools/routing_batch/_teardrop_cleanup_b09_2.py --list
  python -I tools/routing_batch/_teardrop_cleanup_b09_2.py --delete
"""
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
BOARD = 'B09-2_FC2'
BASE = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', BOARD)
W = os.environ.get('B092_W') or '5adf5b61-e21f-4f17-824f-174e98216f78'
DOC = '4712cbb3e3f11a83'
PROJECT = '74CNN-BRD'


def exec_js(code, timeout=300):
    env = dict(os.environ)
    env['MSYS_NO_PATHCONV'] = '1'
    p = subprocess.run(['easyeda', 'debug', 'exec', '--timeout', str(timeout),
                        '--window', W, '--project', PROJECT, '--doc', DOC,
                        '--code', code],
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=env, cwd=ROOT, timeout=timeout + 60)
    out = p.stdout or ''
    try:
        d = json.loads(out[out.index('{'):out.rindex('}') + 1])
    except Exception:
        raise SystemExit('exec parse error: %s %s' % (out[:400], (p.stderr or '')[:400]))
    if d.get('ok') is not True:
        raise SystemExit('exec not ok: %s' % json.dumps(d, ensure_ascii=False)[:500])
    return d['result'].get('value')


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else '--list'
    nets = json.load(open(os.path.join(BASE, '_rejected_nets.json'), encoding='utf-8'))
    baseline = set(json.load(open(os.path.join(BASE, '_baseline_teardrop_ids.json'),
                                 encoding='utf-8')))

    code = (
        "const nets = %s;\n"
        "const out = {};\n"
        "for (const n of nets) {\n"
        "  const r = await eda.pcb_Net.getAllPrimitivesByNet(n);\n"
        "  out[n] = r.filter(p => p && p.type === 'TearDrop')\n"
        "            .map(p => ({id: p.globalIndex, locked: !!p.locked, layer: p.layerId}));\n"
        "}\n"
        "return out;" % json.dumps(nets)
    )
    data = exec_js(code, timeout=600)
    allids = []
    per_net = {}
    locked = 0
    for n, lst in data.items():
        ids = [e['id'] for e in lst]
        per_net[n] = ids
        allids += ids
        locked += sum(1 for e in lst if e['locked'])

    new_ids = [i for i in allids if i not in baseline]
    kept = [i for i in allids if i in baseline]
    print('nets enumerated          : %d' % len(nets))
    print('teardrop prims on them   : %d' % len(allids))
    print('  in baseline id set     : %d  (MUST KEEP)' % len(kept))
    print('  NOT in baseline (NEW)  : %d  (plan-apply artefacts)' % len(new_ids))
    print('  locked among NEW       : %d' % locked)
    json.dump({'per_net': per_net, 'all_ids': allids, 'new_ids': new_ids,
               'kept_ids': kept},
              open(os.path.join(BASE, '_teardrop_inventory.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)

    if mode != '--delete':
        print('(list only; pass --delete to remove the NEW ones)')
        return

    if not new_ids:
        print('nothing to delete')
        return

    deleted = 0
    failed = []
    CH = 60
    for i in range(0, len(new_ids), CH):
        batch = new_ids[i:i + CH]
        c = ("const ids = %s;\n"
             "const ok = await eda.pcb_PrimitivePolyline.delete(ids);\n"
             "return {ok: ok, n: ids.length};" % json.dumps(batch))
        v = exec_js(c, timeout=300)
        if v.get('ok'):
            deleted += len(batch)
        else:
            failed += batch
        print('  batch %d-%d -> ok=%s' % (i, i + len(batch), v.get('ok')), flush=True)

    print('DELETE result: deleted=%d failed=%d' % (deleted, len(failed)))
    json.dump({'deleted': deleted, 'failed': failed, 'requested': len(new_ids)},
              open(os.path.join(BASE, '_teardrop_delete_result.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    main()
