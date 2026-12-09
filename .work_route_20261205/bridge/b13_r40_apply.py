#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13 r40（持edalock）：24个+VLED焊盘东20打孔 + Q19 GND压既有孔 + 删GND orphan stub。
 删: GND L15线 50a127cf (3572.4,-160.63)->(3570,-160.63) 现场坐标唯一核后删。
 写: 每焊盘 L2 W20横线至(x+20,y) + 新孔(15.75/11.81); Q19: (3572.4,-160.6)->(3570,-160.6)->(3570,-128.3) W20压既有孔。
save+pour x2+原生DRC。L18若仍无填充条目,本批孔与线仍验证: DRC看+VLED是否认连。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B13_r40_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B13_LUT_REF'
plan=json.load(open('.work_route_20261205/bridge/B13_r40c_plan.json',encoding='utf-8'))
snap=json.load(open('.work_route_20261205/bridge/B13_LUT_REF_snap_now.json',encoding='utf-8'))
padmap={}
for c in snap['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')=='+VLED':
            padmap[c.get('designator')]=(float(p['x']),float(p['y']))
CLUSTERS=[]
for (nm,pick) in plan:
    if pick is None: continue
    x,y=padmap[nm]; vx,vy,W=pick
    CLUSTERS.append((nm,'+VLED',[(2,x,y,vx,vy,float(W))],[(vx,vy)]))
CLUSTERS.append(('Q19','GND',[(2,3572.4,-160.6,3570.0,-160.6,20.0),(2,3570.0,-160.6,3570.0,-128.3,20.0)],[]))
rec={'board':board,'deleted':[],'written_segs':[],'written_vias':[],'failed':[],'clusters':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b13-r40'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B13_r40_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B13_r40_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    lines=snap0['copper']['lines']
    hits=[str(l.get('primitiveId') or '') for l in lines if (l.get('net') or '')=='GND' and l.get('layer')==15
          and abs(float(l['startX'])-3572.4)<0.6 and abs(float(l['startY'])+160.63)<0.6
          and abs(float(l['endX'])-3570.0)<0.6 and abs(float(l['endY'])+160.63)<0.6]
    rec['del_hits']=len(hits)
    if len(hits)!=1:
        rec['error']='del coord hits=%d'%len(hits); log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B13_r40_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT del'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%hits[0]
    rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
    rec['deleted'].append({'id':hits[0],'rc':rc}); log(' del %s rc=%d'%(hits[0][:12],rc))
    if rc!=0:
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r40_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias']); rec['npoured']=len(snap.get('poured') or [])
            log('snap saved lines=%d vias=%d poured=%d'%(rec['nlines'],rec['nvias'],rec['npoured']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B13_r40_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d del=%d poured=%s'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias']),len(rec['deleted']),rec.get('npoured')))
