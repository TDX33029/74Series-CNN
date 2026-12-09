#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r13 最小验证（持edalock）：3簇「中心同层引出 -> 孔落填充条目」桥。
U1024_13/U1024_15 (+5V TH垫, L16直引+孔落97/98条目), Q1010.2 (GND L2引出+孔落多层条目)。
写后 save+pour-rebuild x2+原生DRC。先落盘日志再打印。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open('.work_route_20261205/bridge/B01_SUPERVISOR_r13_apply.log','w',encoding='utf-8').write('\n'.join(LOG))

board='B01_SUPERVISOR'
# (net, layer, x1,y1,x2,y2)
SEGS=[
 ('+5V',16,3359.1,-247.0,3409.1,-247.0),
 ('+5V',16,3359.1,-447.0,3409.1,-447.0),
 ('GND',2,3552.4,-422.1,3587.8,-457.5),
]
VIAS=[
 ('+5V',3409.1,-247.0),
 ('+5V',3409.1,-447.0),
 ('GND',3587.8,-457.5),
]
rec={'board':board,'written_segs':[],'written_vias':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b01-r13'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r13_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r13_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    for (net,lay,x1,y1,x2,y2) in SEGS:
        rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','6']+base,600)
        if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2]); log(' track OK %s L%d (%s,%s)->(%s,%s)'%(net,lay,x1,y1,x2,y2))
        else:
            rec['failed'].append({'seg':[net,lay,x1,y1,x2,y2],'tail':(so or '')[-300:]}); log(' track FAIL %s rc=%d'%(net,rc))
    for (net,vx,vy) in VIAS:
        rc,so=PF.call(['pcb','via','--x','%.2f'%vx,'--y','%.2f'%vy,'--net',net]+base,600)
        if rc==0: rec['written_vias'].append([net,vx,vy]); log(' via OK %s (%s,%s)'%(net,vx,vy))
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
        fn='.work_route_20261205/bridge/%s_snap_now.json'%board
        if snap and snap.get('copper') and snap['copper'].get('lines'):
            bak='.work_route_20261205/dumps_now/%s.json.bak_r13_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r13_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias'])))
