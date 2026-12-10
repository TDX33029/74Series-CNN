#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8: 删除同坐标重复GND过孔其一(e255/e235同心距0) -> save/rebuild/DRC。持edalock。"""
import json, os, sys, time, shutil, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B04R_CONV1-8'
rec={'board':board}
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=7200, tag='B04R8-holefix'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    json.dump(snap,open('.work_route_20261205/bridge/B04R8_snap_before_holefix.json','w',encoding='utf-8'),ensure_ascii=False)
    # find duplicate vias: same (net, round x,y) with >=2 vias center distance <1
    vias=snap['copper']['vias']
    groups=collections.defaultdict(list)
    for v in vias: groups[((v.get('net') or ''),round(float(v['x']),2),round(float(v['y']),2))].append(v)
    dups={k:v for k,v in groups.items() if len(v)>=2}
    print('dup groups:',{k:[x.get('primitiveId') for x in v] for k,v in dups.items()},flush=True)
    rec['dup_groups']={str(k):[x.get('primitiveId') for x in v] for k,v in dups.items()}
    d0=PF.drc_run(base); print('before counts',counts_of(d0),flush=True); rec['before_counts']=counts_of(d0)
    # delete second via of each dup group (keep first), GND only expected
    deleted=[]
    for k,vlist in dups.items():
        for v in vlist[1:]:
            code="await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%v.get('primitiveId')
            rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
            ok=rc==0 and '"ok": true' in (so or '')
            deleted.append({'id':v.get('primitiveId'),'net':v.get('net'),'x':v.get('x'),'y':v.get('y'),'d':v.get('diameter'),'rc':rc,'ok':ok})
            print(' del via',v.get('primitiveId'),v.get('net'),(v.get('x'),v.get('y')),'ok',ok,flush=True)
    rec['deleted']=deleted
    if deleted and all(d['ok'] for d in deleted):
        print('save_ok',PF.save_ok(base),flush=True)
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild rc',rc,flush=True); PF.save_ok(base)
    d1=PF.drc_run(base); rec['after_counts']=counts_of(d1)
    print('after counts',rec['after_counts'],flush=True)
    for v in viols_of(d1)[:10]: print(' ',v.get('rule'),v.get('objType'),v.get('net'),str(v.get('message'))[:150],flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S')
        shutil.copy(f'.work_route_20261205/dumps_now/{board}.json',f'.work_route_20261205/dumps_now/{board}.json.bak_holefix_{ts}')
        json.dump(snap,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
        rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
    json.dump(rec,open('.work_route_20261205/bridge/B04R8_holefix_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
