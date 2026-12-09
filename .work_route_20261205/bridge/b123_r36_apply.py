#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3 r36（持edalock）：ADDR13中段重排。
 删(全文pid由现场坐标核唯一): 1c0615中段 + 06db合并斜段。
 写六段(2446.53由3446.53收回,尾段45精确至3474.634,-1460.602):
  s1(2520.474,-1420.036)->(2493.474,-1447.036)
  s2->(3414,-1447.036) s3->(3420,-1453.036) s4->(3426,-1453.036)
  s5(3426,-1453.036)->(2446.530? no: 3446.530,-1432.500)45 s6->(3474.634,-1460.602)45
离线六段extra0.5全空(终验b123_r36c_probe)。save+pour x2+DRC。尾斜压ADDR10孔离线extra0.5=6.16(已含0.5余量,真实判据5.98,原生6.16过线值同r35前同型已验证可过,此段与原线同位)。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B12-3_r36_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B12-3_HOSTIO'
OLD=[(2520.474,-1420.036,3434.071,-1420.036),(3434.071,-1420.036,3474.634,-1460.602)]
NEW=[(18,'ADDR13',2520.474,-1420.036,2493.474,-1447.036,10.0),
     (18,'ADDR13',2493.474,-1447.036,3414.000,-1447.036,10.0),
     (18,'ADDR13',3414.000,-1447.036,3420.000,-1453.036,10.0),
     (18,'ADDR13',3420.000,-1453.036,3426.000,-1453.036,10.0),
     (18,'ADDR13',3426.000,-1453.036,3446.530,-1432.500,10.0),
     (18,'ADDR13',3446.530,-1432.500,3474.634,-1460.602,10.0)]
rec={'board':board,'deleted':[],'written_segs':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b123-r36'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B12-3_r36_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B12-3_r36_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    lines=snap0['copper']['lines']
    delids=[]
    for (x1,y1,x2,y2) in OLD:
        hits=[str(l.get('primitiveId') or '') for l in lines if (l.get('net') or '')=='ADDR13' and l.get('layer')==18
              and abs(float(l['startX'])-x1)<0.6 and abs(float(l['startY'])-y1)<0.6 and abs(float(l['endX'])-x2)<0.6 and abs(float(l['endY'])-y2)<0.6]
        rec.setdefault('targets',[]).append({'coord':[x1,y1,x2,y2],'hits':len(hits)})
        if len(hits)!=1:
            rec['error']='del coord hits=%d %s'%(len(hits),[x1,y1,x2,y2]); log(rec['error'])
            json.dump(rec,open('.work_route_20261205/bridge/B12-3_r36_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
            print('ABORT del'); sys.exit(1)
        delids.append(hits[0])
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    abort=False
    for oid in delids:
        code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%oid
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted'].append({'id':oid,'rc':rc}); log(' del %s rc=%d'%(oid[:12],rc))
        if rc!=0:
            abort=True; rec['failed'].append({'del':oid,'tail':(so or '')[-300:]})
    if abort:
        rec['error']='del failed, write aborted'
    else:
        for (lay,net,x1,y1,x2,y2,W) in NEW:
            rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','%.0f'%W]+base,600)
            if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2,W]); log(' track OK %s'%net)
            else:
                rec['failed'].append({'seg':[net,lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL %s rc=%d'%(net,rc))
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r36_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B12-3_r36_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d del=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['deleted'])))
