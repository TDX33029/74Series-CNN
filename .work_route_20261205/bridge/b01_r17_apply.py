#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r17写入（持edalock）：4簇已规划桥 + r13两孔原位缩径(删24孔同坐标补15.75孔)。
顺序: 删两旧孔 -> 写9段 -> 写4孔(+2补孔, 与去重) -> save -> pour x2 -> save -> 原生DRC。
日志先落盘后打印; 快照为空不覆盖 dumps_now。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B01_SUPERVISOR_r17_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B01_SUPERVISOR'
plan=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_r17_plan.json',encoding='utf-8'))
SEGS=[tuple(s) for s in plan['segs']]
VIAS=[tuple(v) for v in plan['vias']]
# r13 两孔原位缩径: 删旧24孔, 同坐标补15.75/11.81
DEL_VIAS=[('767075b43c1d50f2','+5V',3409.1,-447.0),('01a2ab8e91038cc5','GND',3587.8,-457.5)]
ADD_VIAS=[('+5V',3409.1,-447.0),('GND',3587.8,-457.5)]
rec={'board':board,'deleted_vias':[],'written_segs':[],'written_vias':[],'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b01-r17'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r17_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r17_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    # 删旧孔(先核对id在现场快照中)
    snap0=PF.snapshot(base)
    live={str(v.get('primitiveId') or '') for v in snap0['copper']['vias']}
    for (pid,net,vx,vy) in DEL_VIAS:
        if pid not in live:
            rec['failed'].append({'del_via_missing':pid}); log(' del via MISSING %s'%pid[:16]); continue
        code="await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%pid
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted_vias'].append({'id':pid,'rc':rc})
        log(' del via %s rc=%d'%(pid[:16],rc))
        if rc!=0: rec['failed'].append({'del_via':pid,'tail':(so or '')[-300:]})
    for (net,lay,x1,y1,x2,y2) in SEGS:
        rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','6']+base,600)
        if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2]); log(' track OK %s L%d (%.1f,%.1f)->(%.1f,%.1f)'%(net,lay,x1,y1,x2,y2))
        else:
            rec['failed'].append({'seg':[net,lay,x1,y1,x2,y2],'tail':(so or '')[-300:]}); log(' track FAIL %s rc=%d'%(net,rc))
    seen=set()
    for (net,vx,vy) in VIAS+ADD_VIAS:
        k=(net,round(vx,2),round(vy,2))
        if k in seen: continue
        seen.add(k)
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r17_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r17_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d del=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias']),len(rec['deleted_vias'])))
