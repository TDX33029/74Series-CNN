#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, io, sys, argparse
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
import matplotlib.patches as mpatches

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ap = argparse.ArgumentParser()
ap.add_argument('--dump', default='.work_b04r_route_20261202/b1_dump.json')
ap.add_argument('--plan', default='.work_b04r_route_20261202/plan_v5.json')
ap.add_argument('--out', default='.work_b04r_route_20261202/plan_v5.png')
ap.add_argument('--nets', default='')
args = ap.parse_args()

d = json.load(io.open(args.dump, encoding='utf-8'))
plan = json.load(io.open(args.plan, encoding='utf-8'))
sel = set(args.nets.split(',')) if args.nets else None

fig, ax = plt.subplots(figsize=(19.7, 16.1), dpi=100)
ax.set_xlim(-20, 3960)
ax.set_ylim(-20, 3250)
ax.set_aspect('equal')
ax.add_patch(Rectangle((0, 0), 3937.008, 3228.346, fill=False, lw=1.5, ec='k'))

for c in d['components']:
    b = c['bbox']
    col = '#6aa9ff' if c['layer'] == 1 else '#ffb36a'
    ax.add_patch(Rectangle((b['minX'], b['minY']), b['maxX']-b['minX'], b['maxY']-b['minY'],
                           fill=False, lw=0.6, ec=col, alpha=0.8))
    for p in c.get('pads', []):
        sh = p['shape']
        r = max(sh[1], sh[2])/2
        ax.add_patch(Circle((p['x'], p['y']), r, fill=False, lw=0.3, ec='#999999', alpha=0.5))

colors = ['#e6194b', '#3cb44b', '#4363d8', '#f58231', '#911eb4', '#008080']
for e in plan:
    if e.get('failed') or (sel and e['net'] not in sel):
        continue
    for s in e['lines']:
        ax.plot([s['X1'], s['X2']], [s['Y1'], s['Y2']], color=colors[s['Layer'] % 6],
                lw=0.7, alpha=0.7)
    for (x, y) in e.get('vias', []):
        ax.add_patch(Circle((x, y), 12, fill=True, color='k', alpha=0.6))

ax.set_title('B04R_CONV1-1 plan: ' + args.plan)
fig.tight_layout()
fig.savefig(args.out)
print('wrote', args.out)
