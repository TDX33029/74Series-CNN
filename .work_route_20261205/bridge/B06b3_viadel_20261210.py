#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b3删除6个与信号线重叠的电源缝合过孔(快照核验) -> save/rebuild/DRC。"""
import json, os, sys, time, shutil, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b3'
TARGETS={'3f751f81bb8417d5':('+5V',156.0,1140.0),'e51ebee5fafbbb63':('+5V',1604.0,1148.0),'e18085057dea9981':('GND',2942.2,447.9),'a6e8ccb9cee998b5':('GND',1607.0,2383.4),'54a35695f03183c7':('+5V',907.0,2300.1),'41605426493f2a77':('+5V',907.0,2673.1)}
rec={'board':board,'targets':{k:list(v) for k,v in TARGETS.items()}}
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=7200, tag='B06b3-viadel'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    vby={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
    bad=[]
    for tid,(net,x,y) in TARGETS.items():
        v=vby.get(tid)
        if not v or (v.get('net') or '')!=net or abs(float(v['x'])-x)>1.0 or abs(float(v['y'])-y)>1.0: bad.append((tid,v))
    print('verify bad:',bad,flush=True)
    if bad:
        rec['error']='verify fail %s'%bad; json.dump(rec,open('.work_route_20261205/bridge/B06b3_viadel_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    d0=PF.drc_run(base); rec['before_counts']=counts_of(d0); print('before',rec['before_counts'],flush=True)
    deleted=[]
    for tid in TARGETS:
        rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%tid],600)
        ok=rc==0 and '"ok": true' in (so or ''); deleted.append({'id':tid,'rc':rc,'ok':ok}); print(' del',tid,'ok',ok,flush=True)
    rec['deleted']=deleted
    if all(d['ok'] for d in deleted):
        print('save_ok',PF.save_ok(base),flush=True)
        for i in range(2):
            rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',i,rc,flush=True); PF.save_ok(base)
            PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    d1=PF.drc_run(base); rec['after_counts']=counts_of(d1)
    print('after',rec['after_counts'],flush=True)
    by=collections.Counter((v.get('rule'),v.get('net')) for v in viols_of(d1))
    for k,c in by.most_common(15): print(' ',c,k,flush=True)
    rec['after_by']=[[str(k),c] for k,c in by.most_common(20)]
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S')
        p=f'.work_route_20261205/dumps_now/{board}.json'
        shutil.copy(p,p+f'.bak_viadel_{ts}')
        json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    json.dump(rec,open('.work_route_20261205/bridge/B06b3_viadel_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
