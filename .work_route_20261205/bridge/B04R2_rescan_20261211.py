#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF, res_all as RA
from edalock import eda_lock
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=1800, tag='B04R2-rescan'):
    proj,pcb=PF.resolve('B04R_CONV1-2'); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    sl=RA._fix_slivers(snap); dy=RA._norm_y(snap); snap['_norm']={'dy':dy}
    json.dump(snap,open('.work_route_20261205/dumps_now/B04R_CONV1-2.json','w',encoding='utf-8'),ensure_ascii=False)
    print('snap comps',len(snap['components']),'lines',len(snap['copper']['lines']),'dy',dy,flush=True)
    d0=PF.drc_run(base); vs=viols_of(d0)
    print('counts',counts_of(d0),flush=True)
    by=collections.Counter((v.get('rule'),v.get('net'),v.get('objType')) for v in vs)
    for k,c in by.most_common(20): print(' ',c,k,flush=True)
    conn={}
    for c in snap['components']:
        if c.get('designator') in ('J1','J2','J3','J4'):
            bb=c.get('bbox') or {}
            conn[c.get('designator')]={'ctr':[round((float(bb['minX'])+float(bb['maxX']))/2,1),round((float(bb['minY'])+float(bb['maxY']))/2,1)] if bb else None,'layer':c.get('layer'),'rot':c.get('rotation')}
    print('conn:',conn,flush=True)
print('DONE')
