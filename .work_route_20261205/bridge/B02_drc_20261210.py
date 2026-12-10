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
with eda_lock(timeout=3600, tag='B02-drc'):
    proj,pcb=PF.resolve('B02_TIMING'); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    d0=PF.drc_run(base)
    print('counts',counts_of(d0),flush=True)
    by=collections.Counter((v.get('rule'),v.get('net')) for v in viols_of(d0))
    for k,c in by.most_common(10): print(' ',c,k,flush=True)
    json.dump({'counts':counts_of(d0),'violations':viols_of(d0)},open('.work_route_20261205/bridge/B02_drc_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
