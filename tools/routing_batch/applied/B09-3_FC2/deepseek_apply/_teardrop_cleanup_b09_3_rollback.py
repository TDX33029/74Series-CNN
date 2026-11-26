#!/usr/bin/env python3
"""Delete orphan TearDrop primitives left by the rolled-back chunk-04 apply.

Scope: ONLY the 3 nets rolled back by pcb rip-up (FC_P2_12 / FC_P2_3 / FC_B0_D2).
`pcb rip-up` deletes tracks+vias but not the auto-created TearDrop polygons, so
after rollback those nets keep orphan teardrops that DRC reports as
"disconnected from other objects of the same network".

Safety gates:
  * runs only on the 3 hard-coded rolled-back nets;
  * refuses to delete any primitive whose id is in the baseline teardrop id set
    (_baseline_teardrop_ids.json, derived from the pre-change DRC);
  * refuses to touch any teardrop on any other net (never enumerated).

Usage:
  python -I .../_teardrop_cleanup_b09_3_rollback.py --list
  python -I .../_teardrop_cleanup_b09_3_rollback.py --delete
"""
import json
import os
import subprocess
import sys

ROOT = r'D:\Document\tempPrj\74Series-CNN'
BASE = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B09-3_FC2', 'deepseek_apply')
W = '5adf5b61-e21f-4f17-824f-174e98216f78'
DOC = '4236c1ccc276d795'
PROJECT = '74CNN-BRD'
NETS = ['/B09_S09_FC2/FC_P2_12', '/B09_S09_FC2/FC_P2_3', '/B09_S09_FC2/FC_B0_D2']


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
        raise SystemExit('exec parse error: %s %s' % (out[:500], (p.stderr or '')[:500]))
    if d.get('ok') is not True:
        raise SystemExit('exec not ok: %s' % json.dumps(d, ensure_ascii=False)[:600])
    return d['result'].get('value')


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else '--list'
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
        "return out;" % json.dumps(NETS)
    )
    data = exec_js(code, timeout=600)
    allids, locked, per_net = [], 0, {}
    for n, lst in data.items():
        ids = [e['id'] for e in lst]
        per_net[n] = ids
        allids += ids
        locked += sum(1 for e in lst if e['locked'])
    keep = [i for i in allids if i in baseline]
    new = [i for i in allids if i not in baseline]
    print('nets enumerated       : %d' % len(NETS))
    print('teardrops found       : %d' % len(allids))
    print('  baseline (KEEP)     : %d' % len(keep))
    print('  new orphans (DELETE): %d' % len(new))
    print('  locked among new    : %d' % locked)
    for n in NETS:
        print('   ', n, len(per_net[n]))
    json.dump({'per_net': per_net, 'all_ids': allids, 'new_ids': new, 'keep_ids': keep},
              open(os.path.join(BASE, '_rollback_teardrop_inventory.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    if keep:
        print('REFUSING: %d teardrops are baseline objects' % len(keep))
    if mode != '--delete':
        print('(list only; pass --delete to remove the orphans)')
        return
    if not new:
        print('nothing to delete')
        return
    if locked:
        raise SystemExit('REFUSING: %d new teardrops are locked' % locked)
    deleted, failed = 0, []
    CH = 40
    for i in range(0, len(new), CH):
        batch = new[i:i + CH]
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
    json.dump({'deleted': deleted, 'failed': failed, 'requested': len(new)},
              open(os.path.join(BASE, '_rollback_teardrop_delete_result.json'), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    main()
