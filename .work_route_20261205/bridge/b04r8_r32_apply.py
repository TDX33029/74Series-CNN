#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8 r32（持edalock）：Q101新孔南移(删ade8f53e+旧线, 写(3162.5,1692.2)W20+新孔) + 删cf81 L18 stub。
R175焊盘保留待用户裁决。save+pour x2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B04R-8_r32_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B04R_CONV1-8'
rec={'board':board,'deleted_lines':[],'deleted_vias':[],'written_segs':[],'written_vias':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b04r8-r32'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r32_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r32_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    lines=snap0['copper']['lines']; vias=snap0['copper']['vias']
    def find_line(lay,x1,y1,x2,y2):
        hits=[str(l.get('primitiveId') or '') for l in lines if l.get('layer')==lay and abs(float(l['startX'])-x1)<0.6 and abs(float(l['startY'])-y1)<0.6 and abs(float(l['endX'])-x2)<0.6 and abs(float(l['endY'])-y2)<0.6]
        return hits
    def find_via(x,y,net):
        return [str(v.get('primitiveId') or '') for v in vias if (v.get('net') or '')==net and abs(float(v['x'])-x)<0.6 and abs(float(v['y'])-y)<0.6]
    dl1=find_line(2,3166.50,1668.20,3166.50,1692.20)
    dl2=find_line(18,3221.30,1482.96,3220.00,1482.96)
    dv=find_via(3166.5,1692.2,'GND')
    if len(dl1)!=1 or len(dl2)!=1 or len(dv)!=1:
        rec['error']='targets line1=%d line2=%d via=%d'%(len(dl1),len(dl2),len(dv)); log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r32_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT missing'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    for oid in dl1+dl2:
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
        segs=[(2,3166.50,1668.20,3162.50,1668.20,20.0),(2,3162.50,1668.20,3162.50,1692.20,20.0)]
        for (lay,x1,y1,x2,y2,W) in segs:
            rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net','GND','--width','%.0f'%W]+base,600)
            if rc==0: rec['written_segs'].append(['GND',lay,x1,y1,x2,y2,W]); log(' track OK Q101b')
            else:
                rec['failed'].append({'seg':['GND',lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL rc=%d'%rc)
        if not rec['failed']:
            rc,so=PF.call(['pcb','via','--x','3162.50','--y','1692.20','--net','GND','--diameter','15.75','--hole','11.81']+base,600)
            if rc==0: rec['written_vias'].append(['GND',3162.5,1692.2]); log(' via OK Q101b')
            else:
                rec['failed'].append({'via':['GND',3162.5,1692.2],'tail':(so or '')[-300:]}); log(' via FAIL rc=%d'%rc)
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r32_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r32_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s'%(rec.get('after_counts'),rec.get('error')))
