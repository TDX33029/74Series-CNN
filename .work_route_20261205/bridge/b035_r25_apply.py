#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-5 r25（持edalock）：三簇仅电源补桥。
 C1: R3008(+VLED,L2)(3458,-880)->(3478,-908) W10直连 + 新孔(3478,-908)落条目7
 C2: Q3007(GND,L2)(3602.4,-2670.6)->(3602.4,-2690.6) W20竖 + 新孔落条目6
 C3: Q3005(GND,L2)(3602.4,-840.6)->(3598.4,-840.6) W20横 + 新孔落条目0/2/6
每簇先写段后下孔。save+pour x2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B03-5_r25_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B03-5_MEMORY'
CLUSTERS=[
 ('C1_R3008','+VLED',[(2,3458.00,-880.00,3478.00,-908.00,10.0)],[(3478.0,-908.0)]),
 ('C2_Q3007','GND',[(2,3602.40,-2670.60,3602.40,-2690.60,20.0)],[(3602.4,-2690.6)]),
 ('C3_Q3005','GND',[(2,3602.40,-840.60,3598.40,-840.60,20.0)],[(3598.4,-840.6)]),
]
rec={'board':board,'written_segs':[],'written_vias':[],'failed':[],'clusters':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b035-r25'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-5_r25_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B03-5_r25_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    for (label,net,segs,holes) in CLUSTERS:
        cok=True
        for (lay,x1,y1,x2,y2,W) in segs:
            rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','%.0f'%W]+base,600)
            if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2,W]); log(' track OK %s %s L%d W%.0f (%.2f,%.2f)->(%.2f,%.2f)'%(label,net,lay,W,x1,y1,x2,y2))
            else:
                cok=False; rec['failed'].append({'cluster':label,'seg':[net,lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL %s rc=%d'%(label,rc))
        if cok:
            for (hx,hy) in holes:
                rc,so=PF.call(['pcb','via','--x','%.2f'%hx,'--y','%.2f'%hy,'--net',net,'--diameter','15.75','--hole','11.81']+base,600)
                if rc==0: rec['written_vias'].append([net,hx,hy]); log(' via OK %s %s (%.2f,%.2f)'%(label,net,hx,hy))
                else:
                    cok=False; rec['failed'].append({'cluster':label,'via':[net,hx,hy],'tail':(so or '')[-300:]}); log(' via FAIL %s rc=%d'%(label,rc))
        rec['clusters'].append({'label':label,'ok':cok})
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r25_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B03-5_r25_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias'])))
