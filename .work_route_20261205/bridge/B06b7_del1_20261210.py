#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b7'; TARGET='9e060278e4a6'
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=3600, tag='B06b7-del1'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    PF.ready(base,pcb,proj,win)
    snap=PF.snapshot(base)
    hits=[v for v in snap['copper']['vias'] if 'UNCONNECTED' in (v.get('net') or '') and abs(float(v['x'])-3500)<1 and abs(float(v['y'])-640)<1]
    print('hits',hits,flush=True)
    assert len(hits)==1
    v=hits[0]; TARGET=str(v.get('primitiveId'))
    rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%TARGET],600)
    val=(PF.jl(so) or {}).get('result',{}).get('value')
    print('del value',val,flush=True); assert val=='ok'
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True); PF.save_ok(base)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    d1=PF.drc_run(base); print('counts',counts_of(d1),flush=True)
    by=collections.Counter((v.get('rule'),v.get('net')) for v in viols_of(d1))
    for k,c in by.most_common(12): print(' ',c,k,flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        json.dump(snap,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
print('DONE')
