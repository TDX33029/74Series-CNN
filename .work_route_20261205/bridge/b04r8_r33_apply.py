#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8 r33（持edalock）：Q101孔南移(删旧孔+两段, 写(3150.5,1700)W10 VH) + 删L18无头链5段。
R175焊盘保留待用户裁决。save+pour x2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B04R-8_r33_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B04R_CONV1-8'
DEL_LINES_COORDS=[
 (2,3166.50,1668.20,3162.50,1668.20),
 (2,3162.50,1668.20,3162.50,1692.20),
 (18,3220.00,1482.96,3220.00,1490.00),
 (18,3220.00,1490.00,3250.00,1490.00),
 (18,3220.00,1482.96,3210.00,1482.96),
 (18,3210.00,1482.96,3210.00,1490.00),
 (18,3210.00,1490.00,3190.00,1490.00),
]
rec={'board':board,'deleted_lines':[],'deleted_vias':[],'written_segs':[],'written_vias':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b04r8-r33'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r33_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r33_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    lines=snap0['copper']['lines']; vias=snap0['copper']['vias']
    delids=[]
    for (lay,x1,y1,x2,y2) in DEL_LINES_COORDS:
        hits=[str(l.get('primitiveId') or '') for l in lines if l.get('layer')==lay and abs(float(l['startX'])-x1)<0.6 and abs(float(l['startY'])-y1)<0.6 and abs(float(l['endX'])-x2)<0.6 and abs(float(l['endY'])-y2)<0.6]
        if len(hits)!=1:
            rec['error']='del coord (%s,%.1f,%.1f) hits=%d'%(lay,x1,y1,len(hits)); log(rec['error'])
            json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r33_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
            print('ABORT del'); sys.exit(1)
        delids.append(hits[0])
    dv=[str(v.get('primitiveId') or '') for v in vias if (v.get('net') or '')=='GND' and abs(float(v['x'])-3162.5)<0.6 and abs(float(v['y'])-1692.2)<0.6]
    if len(dv)!=1:
        rec['error']='del via hits=%d'%len(dv); log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r33_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT delvia'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    for oid in delids:
        code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%oid
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted_lines'].append({'id':oid,'rc':rc}); log(' del line %s rc=%d'%(oid[:12],rc))
        if rc!=0: rec['failed'].append({'del_line':oid,'tail':(so or '')[-300:]})
    code="await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%dv[0]
    rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
    rec['deleted_vias'].append({'id':dv[0],'rc':rc}); log(' del via %s rc=%d'%(dv[0][:12],rc))
    if rc!=0: rec['failed'].append({'del_via':dv[0],'tail':(so or '')[-300:]})
    if rec['failed']:
        rec['error']='del failed, write aborted'
    else:
        segs=[(2,3166.50,1668.20,3166.50,1700.00,10.0),(2,3166.50,1700.00,3150.50,1700.00,10.0)]
        for (lay,x1,y1,x2,y2,W) in segs:
            rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net','GND','--width','%.0f'%W]+base,600)
            if rc==0: rec['written_segs'].append(['GND',lay,x1,y1,x2,y2,W]); log(' track OK Q101c')
            else:
                rec['failed'].append({'seg':['GND',lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL rc=%d'%rc)
        if not rec['failed']:
            rc,so=PF.call(['pcb','via','--x','3150.50','--y','1700.00','--net','GND','--diameter','15.75','--hole','11.81']+base,600)
            if rc==0: rec['written_vias'].append(['GND',3150.5,1700.0]); log(' via OK Q101c')
            else:
                rec['failed'].append({'via':['GND',3150.5,1700.0],'tail':(so or '')[-300:]}); log(' via FAIL rc=%d'%rc)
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r33_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r33_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s'%(rec.get('after_counts'),rec.get('error')))
