#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b5 LEDPWR_A写入后复核: pour-rebuild x2 + 原生DRC明细分组。持edalock。"""
import json, os, sys, collections, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b5'
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=7200, tag='B06b5-check'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    for i in range(2):
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',i,'rc',rc,flush=True)
        print(' save_ok',PF.save_ok(base),flush=True)
        PF.call(['doc','reload','--doc',pcb,'--window',win],900)
        if not PF.open_doc_api(pcb,win): print(' reopen fail',flush=True)
        time.sleep(2)
    d0=PF.drc_run(base); vs=viols_of(d0)
    print('counts',counts_of(d0),'nviol',len(vs),flush=True)
    groups=collections.Counter(); samples={}
    for v in vs:
        k=(v.get('rule'),v.get('objType'),v.get('obj1Type'),v.get('obj2Type'),v.get('net'))
        groups[k]+=1; samples.setdefault(k,v)
    for k,c in groups.most_common(20):
        print(' ',c,k,'|',str(samples[k].get('message'))[:160],flush=True)
    json.dump({'counts':counts_of(d0),'violations':vs},open('.work_route_20261205/bridge/B06b5_after_ledpwr_drc.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
