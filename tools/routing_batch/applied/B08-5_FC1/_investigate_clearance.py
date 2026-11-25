#!/usr/bin/env python3
"""Inspect source of clearance violations for B08-5_FC1 final DRC."""
import json
import os
import re

ROOT = r'D:\Document\tempPrj\74Series-CNN'
BASE = os.path.join(ROOT, 'tools', 'routing_batch', 'plans', 'B08-5_FC1', 'chunks')
APPLIED = os.path.join(ROOT, 'tools', 'routing_batch', 'applied', 'B08-5_FC1')
NETS = ['/B08_S09_FC1/FC_POINT_LAST', '$2N2392', 'FC1_REQ_START']

manifest = json.load(open(os.path.join(BASE, 'manifest.json'), encoding='utf-8'))
for net in NETS:
    print('=== %s ===' % net)
    for entry in manifest:
        if net not in entry['nets']:
            continue
        fn = re.search(r'chunk_\d+[a-z]?\.json', entry['file']).group(0)
        plan = json.load(open(os.path.join(BASE, fn), encoding='utf-8'))
        for n in plan:
            if n['net'] == net:
                print(' PLAN file=%s vias=%d' % (fn, len(n.get('vias', []))))
                for v in n.get('vias', []):
                    print('  PLAN VIA', json.dumps(v, ensure_ascii=False))
    after = json.load(open(os.path.join(APPLIED, '_after_chunks.json'), encoding='utf-8'))
    for v in after['copper']['vias']:
        if v.get('net') == net:
            print('  AFTER VIA', json.dumps(v, ensure_ascii=False))
