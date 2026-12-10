#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, shutil, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b3'; TARGET='c0457bbe740a43ca'
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=7200, tag='B06b3-viadel2'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    PF.ready(base,pcb,proj,win)
    snap=PF.snapshot(base)
    vby={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
    v=vby.get(TARGET); print('target',v,flush=True)
    assert v and (v.get('net') or '')=='+5V' and abs(float(v['x'])-720)<1 and abs(float(v['y'])-2988)<1, 'verify fail'
    rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%TARGET],600)
    print('del rc',rc,'ok','"ok": true' in (so or ''),flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    for i in range(2):
        PF.call(['pcb','pour-rebuild']+base,2400); PF.save_ok(base)
        PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    d1=PF.drc_run(base)
    print('after counts',counts_of(d1),flush=True)
    by=collections.Counter((v.get('rule'),v.get('net')) for v in viols_of(d1))
    for k,c in by.most_common(15): print(' ',c,k,flush=True)
    for v in viols_of(d1):
        if v.get('rule')=='Clearance Error': print(' CLR',str(v.get('message'))[:180],flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
        shutil.copy(p,p+f'.bak_viadel2_{ts}'); json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
print('DONE')
