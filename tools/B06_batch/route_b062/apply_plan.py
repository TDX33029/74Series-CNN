#!/usr/bin/env python3
"""Apply a routing plan to the live PCB in chunks via `easyeda pcb plan-apply`.

Usage: python -I apply_plan.py <plan.json> <chunk_dir> [chunk_size]
Stops at the first failed chunk; prints per-chunk results.
"""
import json
import os
import subprocess
import sys

PROJ = '74CNN-BRD'
DOC = 'b4821cc3c9ac1c41'
PROJ_UUID = '86c1d8c59be2462ebb49fab075a5c297'
LAYER_MAP = '0=1,1=2,2=15,3=16,4=17,5=18'


def main():
    plan = json.load(open(sys.argv[1], encoding='utf-8'))
    outdir = sys.argv[2]
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    os.makedirs(outdir, exist_ok=True)
    chunks = [plan[i:i + size] for i in range(0, len(plan), size)]
    print('plan nets %d, chunks %d (size %d)' % (len(plan), len(chunks), size), flush=True)
    for ci, ch in enumerate(chunks):
        path = os.path.join(outdir, 'chunk_%03d.json' % ci)
        json.dump(ch, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        cmd = ['easyeda', 'pcb', 'plan-apply', '--plan', path,
               '--project-uuid', PROJ_UUID, '--layer-map', LAYER_MAP,
               '--project', PROJ, '--doc', DOC, '--passes', '3']
        p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        out = p.stdout or ''
        # keep only the JSON object (skip staleRisk warning lines)
        start = out.find('{')
        data = None
        if start >= 0:
            try:
                data = json.loads(out[start:])
            except Exception:
                data = None
        ok = bool(data and data.get('ok') and data.get('reconciled'))
        nets = [e['net'] for e in ch]
        print('[%d/%d] %s -> ok=%s reconciled=%s created=%s/%s rc=%d' % (
            ci + 1, len(chunks), ','.join(nets[:3]) + ('...' if len(nets) > 3 else ''),
            data.get('ok') if data else '?', data.get('reconciled') if data else '?',
            data.get('linesCreated') if data else '?', data.get('viasCreated') if data else '?',
            p.returncode), flush=True)
        if not ok:
            print(out[-4000:], flush=True)
            print('STOP at chunk', ci, flush=True)
            return 1
    print('ALL CHUNKS APPLIED', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
