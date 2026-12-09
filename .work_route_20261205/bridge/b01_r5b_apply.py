#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 第二轮写入（一次性，持edalock）：只写新铜 81 段+16 孔，不删任何对象。
终点为已连通铜面（规划已全量终验）；写后 save+pour-rebuild x2+原生DRC复验落盘。
"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B01_SUPERVISOR'
plan=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_r5added.json'))
segs=[tuple(s) for s in plan['segs']]; vias=[tuple(v) for v in plan['vias']]
assert len(segs)==16 and len(vias)==1, (len(segs), len(vias))
rec={'board':board,'written':[],'failed':[]}
with eda_lock(timeout=7200,tag='b01-r5b'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    if not n:
        rec['error']='文档未就绪'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r5b_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    log('就绪（%d 个器件）'%n)
    d0=PF.drc_run(base)
    def counts(d1):
        res=d1.get('result') if isinstance(d1,dict) else None
        return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
    c0=counts(d0); rec['before_counts']=c0; log('写前 DRC counts=%s'%c0)
    if not PF.drc_ok(d0):
        rec['error']='写前 DRC 无有效输出，中止'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r5b_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT drc'); sys.exit(1)
    for (net,lay,x1,y1,x2,y2) in segs:
        rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','6']+base,600)
        if rc==0: rec['written'].append({'net':net,'layer':lay,'x1':x1,'y1':y1,'x2':x2,'y2':y2})
        else: rec['failed'].append({'line':[net,lay,x1,y1,x2,y2],'tail':(so or '')[-200:]}); log(' track FAIL %s L%s (%s,%s)->(%s,%s)'%(net,lay,x1,y1,x2,y2))
    for (net,vx,vy) in vias:
        rc,so=PF.call(['pcb','via','--x','%.2f'%vx,'--y','%.2f'%vy,'--net',net,'--diameter',str(PF.VIA_D),'--hole',str(PF.VIA_H)]+base,600)
        if rc==0: rec['written'].append({'via':[net,vx,vy]}); log(' via OK %s (%s,%s)'%(net,vx,vy))
        else: rec['failed'].append({'via':[net,vx,vy],'tail':(so or '')[-200:]}); log(' via FAIL %s (%s,%s)'%(net,vx,vy))
    if rec['failed']:
        rec['error']='有失败 %d 项'%len(rec['failed'])
    elif not PF.save_ok(base):
        rec['error']='save 失败'
    else:
        log('save OK，pour-rebuild x2…')
        for i in range(2):
            rc,so=PF.call(['pcb','pour-rebuild']+base,2400); log(' pour-rebuild#%d rc=%d'%(i+1,rc))
            if not PF.save_ok(base): rec['error']='pour后save失败第%d轮'%(i+1); break
    if 'error' not in rec:
        d1=PF.drc_run(base)
        rec['after_counts']=counts(d1); rec['after_passed']=d1.get('passed') if isinstance(d1,dict) else None
        rec['conn_nets']=PF.conn_nets(d1)
        if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
        log('== 写后 DRC counts=%s passed=%s'%(rec['after_counts'],rec['after_passed']))
    try:
        snap=PF.snapshot(base); ts=time.strftime('%Y%m%d_%H%M%S')
        fn='.work_route_20261205/bridge/%s_snap_now.json'%board
        bak='.work_route_20261205/dumps_now/%s.json.bak_r2_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r5b_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('after_counts'),'passed=',rec.get('after_passed'),'err=',rec.get('error'),'written=',len(rec.get('written') or []),'failed=',len(rec.get('failed') or []))
