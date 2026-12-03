#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""For one project: list PCB documents and dump each board's geometry.

usage: dump_project_boards.py <window> <project_uuid> <outdir>
"""
import json, os, subprocess, sys, time

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def run(args, timeout=900):
    t0 = time.time()
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        return r.returncode, r.stdout + r.stderr, time.time() - t0
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or '') + 'TIMEOUT', time.time() - t0


def jload(txt):
    i = txt.find('{')
    if i < 0:
        raise ValueError('no json: ' + txt[:200])
    return json.JSONDecoder().raw_decode(txt[i:])[0]


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='dump'):
        return _main()


def _main():
    win, proj, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(outdir, exist_ok=True)
    print('opening project', proj, flush=True)
    rc, so, dt = run(['project', 'open', '--window', win, '--project-uuid', proj,
                      '--allow-discard-unsaved', '--skip-version-check'], timeout=300)
    print(' open rc', rc, round(dt), so[-160:].replace('\n', ' '), flush=True)
    if rc != 0:
        return 1
    rc, so, dt = run(['pcb', 'docs', '--project', proj, '--window', win], timeout=300)
    open(os.path.join(outdir, 'pcb_docs.txt'), 'w', encoding='utf-8').write(so)
    try:
        d = jload(so)
    except Exception as e:
        print(' docs parse fail', e, so[:300])
        return 2
    docs = d.get('result') or d
    if isinstance(docs, dict):
        docs = docs.get('pcbs') or docs.get('documents') or docs.get('docs') or []
    print(' pcb docs:', len(docs), flush=True)
    json.dump(docs, open(os.path.join(outdir, 'pcb_docs.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    for doc in docs:
        uuid = doc.get('uuid') or doc.get('docId') or doc.get('id')
        name = doc.get('name') or doc.get('title') or uuid
        safe = ''.join(ch if ch.isalnum() or ch in '-_.' else '_' for ch in name)[:60]
        out = os.path.join(outdir, f'{safe}_{uuid[:8]}.json')
        rc, so, dt = run(['pcb', 'dump', '--include-copper', '--out', out,
                          '--doc', uuid, '--project', proj, '--window', win], timeout=900)
        print(f'  dump {name} rc={rc} {dt:.0f}s -> {os.path.basename(out)}', flush=True)
        if rc != 0:
            print('   ' + so[-200:].replace('\n', ' '), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
