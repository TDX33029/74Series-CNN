#!/usr/bin/env python3
"""Split a large plan_fixed.json into balanced small batches for serial apply.

Each chunk keeps whole nets together (never splits a net) and stays under an
object budget. Emits chunks/chunk_NN.json plus manifest.json.

Usage:
  python -I tools/routing_batch/make_chunks.py <plan_fixed.json> [budget]
Default budget = 250 copper objects (lines + vias).
"""
import json
import os
import sys


def main():
    src = sys.argv[1]
    budget = int(sys.argv[2]) if len(sys.argv) > 2 else 250
    out = os.path.join(os.path.dirname(src), 'chunks')
    os.makedirs(out, exist_ok=True)
    plan = json.load(open(src, encoding='utf-8'))
    entries = sorted(plan, key=lambda e: -(len(e['lines']) + len(e['vias'])))
    chunks, cur, cost = [], [], 0
    for e in entries:
        c = len(e['lines']) + len(e['vias'])
        if cur and cost + c > budget:
            chunks.append(cur)
            cur, cost = [], 0
        cur.append(e)
        cost += c
    if cur:
        chunks.append(cur)
    manifest = []
    for i, ch in enumerate(chunks, 1):
        p = os.path.join(out, 'chunk_%02d.json' % i)
        json.dump(ch, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        manifest.append({
            'file': p,
            'nets': [e['net'] for e in ch],
            'lines': sum(len(e['lines']) for e in ch),
            'vias': sum(len(e['vias']) for e in ch),
        })
    json.dump(manifest, open(os.path.join(out, 'manifest.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False, indent=1)
    print('plan=%s chunks=%d nets=%d lines=%d vias=%d' % (
        src, len(chunks), len(plan),
        sum(m['lines'] for m in manifest), sum(m['vias'] for m in manifest)))


if __name__ == '__main__':
    main()
