#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-2 r23（持edalock）：删旧直通线1a26d4e3, 写南绕三段(3812.86,-770.358)->(3710,-770.358)->(3670,-810.358)->(3570,-810.358)->(3530,-770.358)->(3475.0012,-770.358)。
实际写: 中间三段 + 两端衔接段(共点必须精确)。save+pour x2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B03-2_r23_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B03-2_MEMORY'
OLD_ID='1a26d4e35a09f231'
NET='$2N1368'; LAY=16; W=10.0
# 从东端(3812.8603,-770.358)到西端(3475.0012,-770.358), 南绕40
SEGS=[
 (NET,LAY,3812.8603,-770.358,3710.0,-770.358,W),
 (NET,LAY,3710.0,-770.358,3670.0,-810.358,W),
 (NET,LAY,3670.0,-810.358,3570.0,-810.358,W),
 (NET,LAY,3570.0,-810.358,3530.0,-770.358,W),
 (NET,LAY,3530.0,-770.358,3475.0012,-770.358,W),
]
rec={'board':board,'deleted':[],'written_segs':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b0322-r23'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-2_r23_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B03-2_r23_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    live={str(l.get('primitiveId') or '') for l in snap0['copper']['lines']}
    if OLD_ID not in live:
        rec['error']='old line missing on board, abort'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-2_r23_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT missing'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%OLD_ID
    rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
    rec['deleted'].append({'id':OLD_ID,'rc':rc}); log(' del old line rc=%d'%rc)
    if rc!=0: rec['failed'].append({'del':OLD_ID,'tail':(so or '')[-300:]})
    for (net,lay,x1,y1,x2,y2,W) in SEGS:
        rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','%.0f'%W]+base,600)
        if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2,W]); log(' track OK L%d (%.1f,%.1f)->(%.1f,%.1f)'%(lay,x1,y1,x2,y2))
        else:
            rec['failed'].append({'seg':[net,lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL rc=%d'%rc)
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r23_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B03-2_r23_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs'])))
