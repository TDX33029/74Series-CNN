#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用复核: pour-rebuild x2 + save/reload + 原生DRC明细分组。用法: python check_board_20261210.py <board> [snapdest]"""
import json, os, sys, collections, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board=sys.argv[1]
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=7200, tag='check-board'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    for i in range(2):
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',i,'rc',rc,flush=True)
        print(' save_ok',PF.save_ok(base),flush=True)
        PF.call(['doc','reload','--doc',pcb,'--window',win],900)
        PF.open_doc_api(pcb,win); time.sleep(2)
    d0=PF.drc_run(base); vs=viols_of(d0)
    print('counts',counts_of(d0),'nviol',len(vs),flush=True)
    groups=collections.Counter(); samples={}
    for v in vs:
        k=(v.get('rule'),v.get('objType'),v.get('obj1Type'),v.get('obj2Type'),v.get('net'))
        groups[k]+=1; samples.setdefault(k,v)
    for k,c in groups.most_common(20):
        print(' ',c,k,'|',str(samples[k].get('message'))[:150],flush=True)
    json.dump({'board':board,'counts':counts_of(d0),'violations':vs},open(f'.work_route_20261205/bridge/{board}_check_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S')
        p=f'.work_route_20261205/dumps_now/{board}.json'
        if os.path.exists(p): shutil.copy(p,p+f'.bak_check_{ts}')
        json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
        print('snap saved lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
print('DONE')
