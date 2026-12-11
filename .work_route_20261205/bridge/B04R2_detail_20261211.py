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
with eda_lock(timeout=1800, tag='B04R2-detail'):
    proj,pcb=PF.resolve('B04R_CONV1-2'); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    import time; time.sleep(3); PF.open_doc_api(pcb,win)
    PF.ready(base,pcb,proj,win)
    d0=PF.drc_run(base)
    snap=PF.snapshot(base)
    padmap={}
    for c in snap['components']:
        for p in c.get('pads') or []: padmap[str(p.get('primitiveId'))]=(c.get('designator'),p.get('padNumber'),p.get('net'))
    vby={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
    lby={str(l.get('primitiveId')):l for l in snap['copper']['lines']}
    for v in viols_of(d0):
        if v.get('net') in ('AUTO_2N2544','AUTO_2N2673','AUTO_2N2679','AUTO_2N2782') or v.get('rule')=='Clearance Error':
            print(v.get('rule'),v.get('objType'),v.get('net'),str(v.get('message'))[:170],flush=True)
            for o in v.get('objs') or []:
                o=str(o)
                if o in padmap: print('  PAD',padmap[o],flush=True)
                elif o in vby: print('  VIA',o[:12],vby[o].get('net'),(vby[o].get('x'),vby[o].get('y')),flush=True)
                elif o in lby: print('  LINE',o[:12],lby[o].get('net'),'L%s w%s'%(lby[o].get('layer'),lby[o].get('lineWidth')),(round(float(lby[o]['startX']),1),round(float(lby[o]['startY']),1),round(float(lby[o]['endX']),1),round(float(lby[o]['endY']),1)),flush=True)
                else: print('  OBJ?',o[:24],flush=True)
print('DONE')
