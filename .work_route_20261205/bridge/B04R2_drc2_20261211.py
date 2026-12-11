#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=1800, tag='B04R2-drc2'):
    proj,pcb=PF.resolve('B04R_CONV1-2'); win=PF.window(); print('win LOCKED',win,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','120','--code',code],300)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3)
    print('open_doc:',ex('var t=await eda.dmt_EditorControl.openDocument("%s"); var d=await eda.dmt_SelectControl.getCurrentDocumentInfo(); return JSON.stringify({tab:String(t),doc:d&&d.uuid,typ:d&&d.documentType});'%pcb),flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    print('current:',ex('var d=await eda.dmt_SelectControl.getCurrentDocumentInfo(); return JSON.stringify(d);'),flush=True)
    d0=PF.drc_run(base)
    print('counts',counts_of(d0),flush=True)
    by=collections.Counter((v.get('rule'),v.get('net'),v.get('objType')) for v in viols_of(d0))
    for k,c in by.most_common(25): print(' ',c,k,flush=True)
print('DONE')
