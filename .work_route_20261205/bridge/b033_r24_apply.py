#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-3 r24（持edalock）：删$3N343旧直通线dec1f754+无效L17 stub 5d9d60d7,
写$3N343四段(H/45/H/45,W10,南偏5绕GND孔) + Q3009两段GND桥(W20,H+V压既有孔心)。save+pour x2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B03-3_r24_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B03-3_MEMORY'
DEL_IDS=['dec1f754e114ac2e','5d9d60d71e36e7e5']
NET='$3N343'; LAY=2
SEGS=[
 (NET,LAY,3680.58,-1655.39,3660.58,-1655.39,10.0),
 (NET,LAY,3660.58,-1655.39,3655.58,-1660.39,10.0),
 (NET,LAY,3655.58,-1660.39,3505.65,-1660.39,10.0),
 (NET,LAY,3505.65,-1660.39,3500.65,-1655.39,10.0),
 ('GND',2,3602.40,-770.63,3600.00,-770.63,20.0),
 ('GND',2,3600.00,-770.63,3600.00,-738.30,20.0),
]
rec={'board':board,'deleted':[],'written_segs':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b033-r24'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-3_r24_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B03-3_r24_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    live={str(l.get('primitiveId') or '') for l in snap0['copper']['lines']}
    missing=[i for i in DEL_IDS if i not in live]
    if missing:
        rec['error']='del target missing on board: %s'%missing; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-3_r24_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT missing'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    for oid in DEL_IDS:
        code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%oid
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted'].append({'id':oid,'rc':rc}); log(' del %s rc=%d'%(oid[:12],rc))
        if rc!=0: rec['failed'].append({'del':oid,'tail':(so or '')[-300:]})
    if rec['failed']:
        rec['error']='del failed %d, write aborted'%len(rec['failed'])
    else:
        for (net,lay,x1,y1,x2,y2,W) in SEGS:
            rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','%.0f'%W]+base,600)
            if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2,W]); log(' track OK %s L%d W%.0f (%.2f,%.2f)->(%.2f,%.2f)'%(net,lay,W,x1,y1,x2,y2))
            else:
                rec['failed'].append({'seg':[net,lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL rc=%d %s'%(rc,(so or '')[-200:]))
        if rec['failed']:
            rec['error']='failed %d'%len(rec['failed'])
        elif not PF.save_ok(base):
            rec['error']='save fail'
        else:
            for i in range(2):
                rc,so=PF.call(['pcb','pour-rebuild']+base,2400); log('pour#%d rc=%d'%(i+1,rc))
                if not PF.save_ok(base): rec['error']='pour save fail'; break
    if 'error' not in rec:
        d1=PF.drc_run(base)
        rec['after_counts']=counts(d1); rec['after_passed']=d1.get('passed') if isinstance(d1,dict) else None
        rec['conn_nets']=PF.conn_nets(d1)
        if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
        log('after counts=%s passed=%s conn=%s'%(rec['after_counts'],rec['after_passed'],rec['conn_nets']))
    try:
        snap=PF.snapshot(base); ts=time.strftime('%Y%m%d_%H%M%S')
        if snap and snap.get('copper') and snap['copper'].get('lines'):
            fn='.work_route_20261205/bridge/%s_snap_now.json'%board
            bak='.work_route_20261205/dumps_now/%s.json.bak_r24_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B03-3_r24_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d del=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['deleted'])))
