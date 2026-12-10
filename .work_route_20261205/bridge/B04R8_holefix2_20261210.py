#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8删冗余GND孔881e3749(3150.5,1700,与3fbdcef5同走线仅距9.5) -> save/rebuild/DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B04R_CONV1-8'; TARGET='881e3749d9c66c05'
rec={'board':board}
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=7200, tag='B04R8-holefix2'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    vby={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
    v=vby.get(TARGET)
    print('target via:',v,flush=True)
    rec['target']=v
    if not v or (v.get('net') or '')!='GND' or abs(float(v['x'])-3150.5)>0.6 or abs(float(v['y'])-1700)<0.6:
        pass
    if not v or (v.get('net') or '')!='GND' or abs(float(v['x'])-3150.5)>0.6 or abs(float(v['y'])-1700)>0.6:
        rec['error']='target verify fail, abort'; json.dump(rec,open('.work_route_20261205/bridge/B04R8_holefix2_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    d0=PF.drc_run(base); rec['before_counts']=counts_of(d0); print('before',rec['before_counts'],flush=True)
    rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%TARGET],600)
    ok=rc==0 and '"ok": true' in (so or '')
    rec['deleted']={'id':TARGET,'rc':rc,'ok':ok}; print('del ok',ok,flush=True)
    if ok:
        print('save_ok',PF.save_ok(base),flush=True)
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True); PF.save_ok(base)
    d1=PF.drc_run(base); rec['after_counts']=counts_of(d1)
    print('after',rec['after_counts'],flush=True)
    for v in viols_of(d1)[:10]: print(' ',v.get('rule'),v.get('objType'),v.get('net'),str(v.get('message'))[:150],flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S')
        shutil.copy(f'.work_route_20261205/dumps_now/{board}.json',f'.work_route_20261205/dumps_now/{board}.json.bak_holefix2_{ts}')
        json.dump(snap,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
    json.dump(rec,open('.work_route_20261205/bridge/B04R8_holefix2_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
