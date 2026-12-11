#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF, res_all as RA
from edalock import eda_lock
board='B04R_CONV1-2'
with eda_lock(timeout=3600, tag='B04R2-snap'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    sl=RA._fix_slivers(snap); dy=RA._norm_y(snap); snap['_norm']={'dy':dy}
    ts=time.strftime('%Y%m%d_%H%M%S')
    p=f'.work_route_20261205/dumps_now/{board}.json'
    if os.path.exists(p): shutil.copy(p,p+f'.bak_start_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('snap comps',len(snap['components']),'lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),'slivers',sl,'dy',dy,flush=True)
    for c in snap['components']:
        if (c.get('designator') or '').startswith('J'):
            bb=c.get('bbox') or {}
            print(' CONN',c.get('designator'),'ctr',(round((float(bb['minX'])+float(bb['maxX']))/2,1),round((float(bb['minY'])+float(bb['maxY']))/2,1)) if bb else None,'layer',c.get('layer'),'rot',c.get('rotation'),flush=True)
print('DONE')
