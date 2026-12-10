#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=1800, tag='B06b6-detail'):
    proj,pcb=PF.resolve('B06A_CONV2_b6'); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    PF.ready(base,pcb,proj,win)
    d0=PF.drc_run(base)
    for v in viols_of(d0): print(v.get('rule'),v.get('objType'),v.get('net'),v.get('objs'),str(v.get('message'))[:140],flush=True)
    snap=PF.snapshot(base)
    padmap={}
    for c in snap['components']:
        for p in c.get('pads') or []: padmap[str(p.get('primitiveId'))]=(c.get('designator'),p.get('padNumber'),p.get('net'),round(float(p['x']),1),round(float(p['y']),1),p.get('layer'))
    for v in viols_of(d0):
        for o in v.get('objs') or []:
            if str(o) in padmap: print(' PADMAP',o,padmap[str(o)],flush=True)
print('DONE')
