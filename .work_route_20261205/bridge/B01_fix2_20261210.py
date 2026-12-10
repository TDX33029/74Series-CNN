#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01组合收口: 删无焊盘孤岛(27段+2孔,快照核验) -> PF.one重连孤立电源脚 -> 终检DRC。持edalock。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B01_SUPERVISOR'
ISLAND_TRACKS=['74f08e60a5ae6b0d','6b02bc512a27844b','c5a24b63c2a9b9cf','6aba5bff273b8f3f','e3128ef8bf9eade2','d0db73c792cf6953','4e3e15cd77c7813a','3c010f8285abfe5f','f45ecc9cf3e66379','84b90c9e5a5357c7','a294fb2c07433e73','32277751f3ef0f50','2f6973c998934b3d','23b38f75853c180b','d70e055e9aefd9e0','b1c2444bcdf1ce07','d607bbd0e1ff3560','0cfd927683f1cfda','8044db3344206bb8','27054701cc556415','52f5c5d349870f0c','b7196d18ab51f23e','13bc3973f6d9fcb6','c7118373719b7344','121a1c300b29d862','90a908626a7a98d0','9c947e5b44d61d1f']
ISLAND_VIAS=['eafbd7fc1ed18b43','c164c8b1e880b021']
rec={'board':board,'deleted':[]}
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=14400, tag='B01-fix2'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    if not n: rec['error']='not ready'; json.dump(rec,open('.work_route_20261205/bridge/B01_fix2_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    ts=time.strftime('%Y%m%d_%H%M%S')
    snap=PF.snapshot(base)
    json.dump(snap,open(f'.work_route_20261205/dumps_now/B01_SUPERVISOR.json.bak_b01fix2_{ts}','w',encoding='utf-8'),ensure_ascii=False)
    byid={str(l.get('primitiveId')):l for l in snap['copper']['lines']}
    vbyid={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
    miss=[t for t in ISLAND_TRACKS if t not in byid]+[v for v in ISLAND_VIAS if v not in vbyid]
    badnet=[t for t in ISLAND_TRACKS if t in byid and (byid[t].get('net') or '')!='+VLED']+[v for v in ISLAND_VIAS if v in vbyid and (vbyid[v].get('net') or '')!='+VLED']
    print('island verify miss',miss,'badnet',badnet,flush=True)
    rec['island_miss']=miss; rec['island_badnet']=badnet
    if miss or badnet:
        rec['error']='island verify fail, abort deletes'; json.dump(rec,open('.work_route_20261205/bridge/B01_fix2_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    for t in ISLAND_TRACKS:
        rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%t],600)
        ok=rc==0 and '"ok": true' in (so or ''); rec['deleted'].append({'id':t,'kind':'Track','rc':rc,'ok':ok})
    for t in ISLAND_VIAS:
        rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%t],600)
        ok=rc==0 and '"ok": true' in (so or ''); rec['deleted'].append({'id':t,'kind':'Via','rc':rc,'ok':ok})
    print('deleted islands',sum(1 for d in rec['deleted'] if d['ok']),'/',len(rec['deleted']),flush=True)
    if not all(d['ok'] for d in rec['deleted']):
        rec['error']='some deletes failed'; json.dump(rec,open('.work_route_20261205/bridge/B01_fix2_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    if not PF.save_ok(base):
        rec['error']='save after island delete fail'; json.dump(rec,open('.work_route_20261205/bridge/B01_fix2_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    print('saved island deletions',flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild rc',rc,flush=True)
    PF.save_ok(base)
    d0=PF.drc_run(base); print('after island delete counts',counts_of(d0),flush=True)
    rec['after_island_counts']=counts_of(d0)
    # PF.one reconnect orphan power pads (R1017 etc), 3 rounds
    try:
        r1=PF.one(board, rounds=3)
        rec['pf_one']=str(r1)[:500]
    except Exception as e:
        rec['pf_one_error']=repr(e)[:300]; print('PF.one error',e,flush=True)
    d1=PF.drc_run(base); rec['final_counts']=counts_of(d1); rec['final_passed']=d1.get('passed') if isinstance(d1,dict) else None
    print('FINAL counts',rec['final_counts'],'passed',rec['final_passed'],flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        json.dump(snap,open('.work_route_20261205/bridge/B01_snap_after_fix2.json','w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/bridge/B01_snap_after_fix2.json','.work_route_20261205/dumps_now/B01_SUPERVISOR.json')
        rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias']); rec['npoured']=len(snap.get('poured') or [])
    json.dump(rec,open('.work_route_20261205/bridge/B01_fix2_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
