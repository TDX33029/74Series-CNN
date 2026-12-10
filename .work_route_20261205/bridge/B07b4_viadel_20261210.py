#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, shutil, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B07A_POOL2_b4'
VIAS={'45be66128419191d':('+5V'=='x','GND',3504.0,1896.0),'b02f711e4df9e951':(None,'GND',3544.0,1888.0),'9247023985471064':(None,'GND',3225.8,1451.2),'c7c7ac5cf2784e22':(None,'GND',3363.0,1512.2),'0c28759daa7799d8':(None,'GND',3500.2,1390.2)}
TRACKS={'6c3be7eeb100c491':('GND',2),'60a6218ce7adac2e':('GND',2),'f85ae3de7e9da8e7':('GND',2),'c21bdc2748ee98d3':('GND',2),'40ff0f8bfedc11fa':('GND',2),'29ddd1a136ed6494':('GND',2)}
rec={'board':board}
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
with eda_lock(timeout=7200, tag='B07b4-viadel'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    vby={str(v.get('primitiveId')):v for v in snap['copper']['vias']}
    lby={str(l.get('primitiveId')):l for l in snap['copper']['lines']}
    bad=[]
    for tid,(x,net,vx,vy) in VIAS.items():
        v=vby.get(tid)
        if not v or (v.get('net') or '')!=net or abs(float(v['x'])-vx)>1.0 or abs(float(v['y'])-vy)>1.0: bad.append(('via',tid,v))
    for tid,(net,lay) in TRACKS.items():
        l=lby.get(tid)
        if not l or (l.get('net') or '')!=net or l.get('layer')!=lay: bad.append(('track',tid,l))
    print('verify bad:',bad,flush=True)
    if bad:
        rec['error']='verify fail'; json.dump(rec,open('.work_route_20261205/bridge/B07b4_viadel_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    d0=PF.drc_run(base); rec['before_counts']=counts_of(d0); print('before',rec['before_counts'],flush=True)
    deleted=[]
    for tid in VIAS:
        rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%tid],600)
        deleted.append({'id':tid,'kind':'Via','ok':rc==0 and '"ok": true' in (so or '')})
    for tid in TRACKS:
        rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%tid],600)
        deleted.append({'id':tid,'kind':'Track','ok':rc==0 and '"ok": true' in (so or '')})
    rec['deleted']=deleted; print('deleted ok',sum(d['ok'] for d in deleted),'/',len(deleted),flush=True)
    if all(d['ok'] for d in deleted):
        print('save_ok',PF.save_ok(base),flush=True)
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild rc',rc,flush=True); PF.save_ok(base)
        PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    d1=PF.drc_run(base); rec['after_counts']=counts_of(d1)
    print('after',rec['after_counts'],flush=True)
    by=collections.Counter((v.get('rule'),v.get('objType'),v.get('net')) for v in viols_of(d1))
    for k,c in by.most_common(15): print(' ',c,k,'|',str(next(v.get('message') for v in viols_of(d1) if (v.get('rule'),v.get('objType'),v.get('net'))==k))[:140],flush=True)
    snap=PF.snapshot(base)
    if snap and snap.get('copper') and snap['copper'].get('lines'):
        ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
        shutil.copy(p,p+f'.bak_viadel_{ts}'); json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    json.dump(rec,open('.work_route_20261205/bridge/B07b4_viadel_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
