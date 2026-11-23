#!/usr/bin/env python3
"""Read B05-1_POOL1 baseline snapshot; print structure + net list summary."""
import json, sys
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
p = sys.argv[1]
d = json.load(open(p, encoding='utf-8'))
print('TOP KEYS:', list(d.keys()))
print('copperLayers:', d.get('copperLayers'))
print('components:', len(d.get('components', [])))
c = d.get('copper', {})
print('copper keys:', list(c.keys()))
for k in ('lines', 'arcs', 'vias', 'pours', 'poured', 'regions', 'fills'):
    print('  %-8s %d' % (k, len(c.get(k, []))))
nets = d.get('nets')
print('nets type:', type(nets).__name__, 'count:', len(nets) if hasattr(nets, '__len__') else 'n/a')
if isinstance(nets, dict):
    print('nets sample keys:', list(nets.keys())[:10])
elif isinstance(nets, list):
    print('nets sample:', nets[:5])
print('outline:', str(d.get('outline'))[:300])
print('silk count:', len(d.get('silk', [])))
# capture identity
cap = d.get('capture', {})
print('capture identityVerified:', cap.get('identityVerified'))
