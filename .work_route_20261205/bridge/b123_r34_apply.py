#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3 r34（持edalock）：删9条无效GND stub + 七焊盘簇同层引出。
焊盘簇:
 Q7: HV W20压(3570,-488.3)既有孔
 R9003: HV W20压(3420,-818.3) / R9004: HV W20压(3350,-948.3)
 R9008: HV W20压(3420,-1428.3) / R9014: HV W20压(3420,-2718.3) / R9015: HV W20压(3350,-2848.3)
 R9002: W4贴旁新孔(3381,-699)W20 / R9011: 新孔(3295,-2379)经W/H W20
save+pour x2+DRC。Clearance两处(信号线贴GND孔)另行定性。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B12-3_r34_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B12-3_HOSTIO'
DEL_COORDS=[
 (1,3385.00,-821.04,3390.00,-821.04),
 (1,3385.00,-943.04,3380.00,-943.04),
 (15,3385.00,-1431.04,3390.00,-1431.04),
 (15,3385.00,-2843.04,3380.00,-2843.04),
 (17,3315.00,-2355.04,3310.00,-2355.04),
 (1,3572.40,-520.63,3570.00,-520.63),
 (17,3385.00,-2721.04,3390.00,-2721.04),
 (15,3385.00,-699.04,3390.00,-699.04),
]
CLUSTERS=[
 ('Q7','GND',[(2,3572.40,-520.60,3570.00,-520.60,20.0),(2,3570.00,-520.60,3570.00,-488.30,20.0)],[]),
 ('R9003','GND',[(2,3385.00,-821.00,3420.00,-821.00,20.0),(2,3420.00,-821.00,3420.00,-818.30,20.0)],[]),
 ('R9004','GND',[(2,3385.00,-943.00,3350.00,-943.00,20.0),(2,3350.00,-943.00,3350.00,-948.30,20.0)],[]),
 ('R9008','GND',[(2,3385.00,-1431.00,3420.00,-1431.00,20.0),(2,3420.00,-1431.00,3420.00,-1428.30,20.0)],[]),
 ('R9014','GND',[(2,3385.00,-2721.00,3420.00,-2721.00,20.0),(2,3420.00,-2721.00,3420.00,-2718.30,20.0)],[]),
 ('R9015','GND',[(2,3385.00,-2843.00,3350.00,-2843.00,20.0),(2,3350.00,-2843.00,3350.00,-2848.30,20.0)],[]),
 ('R9002','GND',[(2,3385.00,-699.00,3381.00,-699.00,20.0)],[(3381.0,-699.0)]),
 ('R9011','GND',[(2,3315.00,-2355.00,3295.00,-2355.00,20.0),(2,3295.00,-2355.00,3295.00,-2379.00,20.0)],[(3295.0,-2379.0)]),
]
rec={'board':board,'deleted':[],'written_segs':[],'written_vias':[],'failed':[],'clusters':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b123-r34'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B12-3_r34_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B12-3_r34_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    lines=snap0['copper']['lines']
    delids=[]
    for (lay,x1,y1,x2,y2) in DEL_COORDS:
        hits=[str(l.get('primitiveId') or '') for l in lines if l.get('layer')==lay and abs(float(l['startX'])-x1)<0.6 and abs(float(l['startY'])-y1)<0.6 and abs(float(l['endX'])-x2)<0.6 and abs(float(l['endY'])-y2)<0.6]
        if len(hits)!=1:
            rec['error']='del coord (%s,%.1f,%.1f) hits=%d'%(lay,x1,y1,len(hits)); log(rec['error'])
            json.dump(rec,open('.work_route_20261205/bridge/B12-3_r34_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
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
        for (label,net,segs,holes) in CLUSTERS:
            cok=True
            for (lay,x1,y1,x2,y2,W) in segs:
                rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','%.0f'%W]+base,600)
                if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2,W]); log(' track OK %s %s'%(label,net))
                else:
                    cok=False; rec['failed'].append({'cluster':label,'seg':[net,lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL %s rc=%d'%(label,rc))
            if cok:
                for (hx,hy) in holes:
                    rc,so=PF.call(['pcb','via','--x','%.2f'%hx,'--y','%.2f'%hy,'--net',net,'--diameter','15.75','--hole','11.81']+base,600)
                    if rc==0: rec['written_vias'].append([net,hx,hy]); log(' via OK %s (%.2f,%.2f)'%(label,hx,hy))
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r34_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B12-3_r34_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d del=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias']),len(rec['deleted'])))
