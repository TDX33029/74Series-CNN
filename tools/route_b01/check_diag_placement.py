#!/usr/bin/env python3
"""核查EDA现场诊断快照里各板元件是否在板框内(权威)。只读。"""
import sys, json, os, glob
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

files = sorted(glob.glob('tools/route_b01/diag_dumps/*_TIMING.json') +
               glob.glob('tools/route_b01/diag_dumps/*_MEMORY.json') +
               glob.glob('tools/route_b01/diag_dumps/*_CONV1.json'))
# 排除 .capture.json 等非主dump
files = [f for f in files if not f.endswith('.capture.json')]

print('%-20s %-16s %-16s %s' % ('板','元件y范围','板框bbox y','板内元件'))
for p in files:
    d = json.load(open(p, encoding='utf-8'))
    comps = d.get('components', [])
    ys = [float(c['y']) for c in comps]
    ol = d.get('outline', {})
    bbox = ol.get('bbox', {}) if isinstance(ol, dict) else {}
    ymin, ymax = bbox.get('minY', 0), bbox.get('maxY', 0)
    inb = sum(1 for y in ys if ymin <= y <= ymax)
    name = os.path.basename(p).replace('.json', '')
    flag = 'OK' if inb == len(comps) else ('BAD' if inb == 0 else 'PARTIAL')
    print('%-20s [%7.0f,%7.0f] [%7.0f,%6.0f] %d/%d %s' % (
        name, min(ys), max(ys), ymin, ymax, inb, len(comps), flag))
