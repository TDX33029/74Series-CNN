#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-2 r22（持edalock）：L2短引出 (3475,-1091)->(3480,-1090) W20 + 新孔(3480,-1090)落L18条目31。
焊盘同层引出+孔落主填充, 与L18既有短线/竖线同点(3480,-1091)邻近连通由孔贯通六层。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B03-2_r22_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B03-2_MEMORY'
SEGS=[('+VLED',2,3475.0,-1091.0,3480.0,-1090.0,20.0)]
VIAS=[('+VLED',3480.0,-1090.0)]
rec={'board':board,'written_segs':[],'written_vias':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b0322-r22'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-2_r22_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B03-2_r22_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    for (net,lay,x1,y1,x2,y2,W) in SEGS:
        rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','%.0f'%W]+base,600)
        if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2,W]); log(' track OK %s L%d W%.0f'%(net,lay,W))
        else:
            rec['failed'].append({'seg':[net,lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL %s rc=%d'%(net,rc))
    for (net,vx,vy) in VIAS:
        rc,so=PF.call(['pcb','via','--x','%.2f'%vx,'--y','%.2f'%vy,'--net',net,'--diameter','15.75','--hole','11.81']+base,600)
        if rc==0: rec['written_vias'].append([net,vx,vy]); log(' via OK %s (%.1f,%.1f)'%(net,vx,vy))
        else:
            rec['failed'].append({'via':[net,vx,vy],'tail':(so or '')[-300:]}); log(' via FAIL %s rc=%d'%(net,rc))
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r22_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B03-2_r22_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias'])))
