#!/usr/bin/env python3
import glob
import json
import os

CANDS = ('_rolledback_drc.json', '_final_cleanup2_drc.json',
         '_final_cleanup_fix_drc.json', '_final_cleanup_drc.json',
         '_final_fix_drc.json', '_final_chunks_drc.json', '_final_drc.json')
bad = []
checked = 0
for d in sorted(glob.glob('tools/routing_batch/applied/*/')):
    n = os.path.basename(os.path.normpath(d))
    f = next((x for x in CANDS if os.path.exists(d + x)), None)
    if not f:
        continue
    checked += 1
    data = json.load(open(d + f, encoding='utf-8'))
    cl = [v for v in data['violations']
          if 'clearance' in (v.get('rule') or '').lower()]
    if cl:
        nets = sorted({v.get('net') for v in cl})
        bad.append((n, f, len(cl), nets))
print('checked boards:', checked)
print('boards with residual clearance:', len(bad))
for n, f, c, nets in bad:
    print(' ', n, f, c, nets[:8])
