#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3 r35（持edalock）：改两段信号线。
 1) H_A12竖线西偏8: (3362.21,-2542.17)->(3354.21,-2534.17)->(3354.21,-2425.91)->(3362.21,-2417.91) L2 W10 三段
 2) ADDR13横线: 删原线,新线三段(2493.474,-1447.036)->(2520.474,-1420.036)->(3434.071,-1420.036)->(3461.071,-1447.036) L18 W10
    (2518,-1447)直段被ADDR10孔压6.16离线坏,改整长北偏27两斜折:全程段3离线全空,原生ADDR13线与GND孔距由0.149->2.7mm必过)
原线以全称pid核唯一并记录坐标,新建段后pour×2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B12-3_r35_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B12-3_HOSTIO'
OLD1='c0b11a3b31cc5f1e'
OLD2='1f29936f5101bfc4'
NEW1=[(2,'/B12_S10_TOP_IO/H_A12',3362.211,-2542.173,3354.211,-2534.173,10.0),
      (2,'/B12_S10_TOP_IO/H_A12',3354.211,-2534.173,3354.211,-2425.914,10.0),
      (2,'/B12_S10_TOP_IO/H_A12',3354.211,-2425.914,3362.211,-2417.914,10.0)]
NEW2=[(18,'ADDR13',2493.474,-1447.036,2520.474,-1420.036,10.0),
      (18,'ADDR13',2520.474,-1420.036,3434.071,-1420.036,10.0),
      (18,'ADDR13',3434.071,-1420.036,3461.071,-1447.036,10.0)]
rec={'board':board,'deleted':[],'written_segs':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b123-r35'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B12-3_r35_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B12-3_r35_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    lines=snap0['copper']['lines']
    delids=[]
    for pref,exp in [(OLD1,('/B12_S10_TOP_IO/H_A12',2,3362.211,-2542.173,3362.211,-2417.914)),
                     (OLD2,('ADDR13',18,2493.474,-1447.036,3461.071,-1447.036))]:
        hits=[l for l in lines if str(l.get('primitiveId') or '').startswith(pref)]
        ok=(len(hits)==1 and (hits[0].get('net') or '')==exp[0] and hits[0].get('layer')==exp[1]
            and abs(float(hits[0]['startX'])-exp[2])<0.6 and abs(float(hits[0]['startY'])-exp[3])<0.6
            and abs(float(hits[0]['endX'])-exp[4])<0.6 and abs(float(hits[0]['endY'])-exp[5])<0.6)
        rec.setdefault('targets',[]).append({'pref':pref,'hits':len(hits),'ok':bool(ok),
            'coord':([hits[0].get('net'),hits[0].get('layer'),hits[0].get('startX'),hits[0].get('startY'),hits[0].get('endX'),hits[0].get('endY')] if len(hits)==1 else None)})
        if not ok:
            rec['error']='target %s not unique/match hits=%d'%(pref,len(hits)); log(rec['error'])
            json.dump(rec,open('.work_route_20261205/bridge/B12-3_r35_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
            print('ABORT target'); sys.exit(1)
        delids.append(str(hits[0].get('primitiveId') or ''))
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
        for (lay,net,x1,y1,x2,y2,W) in NEW1+NEW2:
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r35_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B12-3_r35_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d del=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['deleted'])))
