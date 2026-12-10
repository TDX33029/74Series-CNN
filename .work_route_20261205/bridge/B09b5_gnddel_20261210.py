#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, shutil, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B09A_FC2_b5'
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=7200, tag='B09b5-gnddel'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    PF.ready(base,pcb,proj,win)
    snap=PF.snapshot(base)
    lby={str(l.get('primitiveId')):l for l in snap['copper']['lines']}
    vby={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
    seg=lby.get('e7b3c81aae01cdc9'); via=vby.get('2b7ca76a7170d8dc')
    print('seg',seg); print('via',via)
    assert seg and (seg.get('net') or '')=='GND' and seg.get('layer')==1, 'seg verify fail'
    assert via and (via.get('net') or '')=='GND', 'via verify fail'
    for tid,kind in (('e7b3c81aae01cdc9','Line'),('2b7ca76a7170d8dc','Via')):
        code="await eda.pcb_Primitive%s.delete('%s'); return 'ok';"%(kind,tid)
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        val=(PF.jl(so) or {}).get('result',{}).get('value')
        print('del',tid,kind,'rc',rc,'value',val,flush=True)
        assert val=='ok', 'delete value not ok'
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True); PF.save_ok(base)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    d1=PF.drc_run(base)
    print('counts',counts_of(d1),flush=True)
    by=collections.Counter((v.get('rule'),v.get('net')) for v in viols_of(d1) if v.get('rule')=='Clearance Error')
    for k,c in by.most_common(10): print(' CLR',c,k,flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
        shutil.copy(p,p+f'.bak_gnddel_{ts}'); json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
print('DONE')
