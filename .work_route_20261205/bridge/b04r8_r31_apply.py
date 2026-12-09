#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8 r31（持edalock）：删10条无效stub + 13焊盘簇同层引出(+R175待裁决不写)。
stub删除按坐标匹配(现场全称校验): L17多条 + L1(a9f2)/L15(7e6b)各一。
焊盘簇(同层新孔, 段后下孔):
 Q103 S16(3166.5,728.2)W20 / Q110 N(3166.5,1424.2)W20 / Q106 S(3166.5,328.2)W20
 Q99 W4(2926.5,480.2)W20 / Q108 E(3186.5,1140.2)W20 / Q105 S(3166.5,460.2)W20
 Q113 N16(3166.5,628.2)W20 / Q90 S(3166.5,1838.2)W20 / Q101 N24(3166.5,1692.2)W20
 Q107 S(3166.5,988.2)W20 / R202 S20diag(2989.3,539)W20点对点
R175(+VLED,3221.3,1483)同层八方向无出路/无合法新孔, 不写, 登记待裁决。
save+pour x2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B04R-8_r31_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B04R_CONV1-8'
DEL_COORDS=[  # (lay,x1,y1,x2,y2)
 (17,3160.00,744.22,3166.49,744.22),
 (1,3166.49,1404.22,3160.00,1404.22),
 (17,3166.49,348.22,3170.00,348.22),
 (17,2930.49,480.22,2940.00,480.22),
 (17,3166.49,1140.22,3160.00,1140.22),
 (17,3170.00,510.00,3170.00,480.22),
 (17,3166.49,612.22,3170.00,612.22),
 (15,3166.49,1858.22,3160.00,1858.22),
 (17,3166.49,1668.22,3160.00,1668.22),
 (17,3166.49,1008.22,3160.00,1008.22),
]
CLUSTERS=[
 ('Q103','GND',[(2,3166.50,744.20,3166.50,728.20,20.0)],[(3166.5,728.2)]),
 ('Q110','GND',[(2,3166.50,1404.20,3166.50,1424.20,20.0)],[(3166.5,1424.2)]),
 ('Q106','GND',[(2,3166.50,348.20,3166.50,328.20,20.0)],[(3166.5,328.2)]),
 ('Q99','GND',[(2,2930.50,480.20,2926.50,480.20,20.0)],[(2926.5,480.2)]),
 ('Q108','GND',[(2,3166.50,1140.20,3186.50,1140.20,20.0)],[(3186.5,1140.2)]),
 ('Q105','GND',[(2,3166.50,480.20,3166.50,460.20,20.0)],[(3166.5,460.2)]),
 ('Q113','GND',[(2,3166.50,612.20,3166.50,628.20,20.0)],[(3166.5,628.2)]),
 ('Q90','GND',[(2,3166.50,1858.20,3166.50,1838.20,20.0)],[(3166.5,1838.2)]),
 ('Q101','GND',[(2,3166.50,1668.20,3166.50,1692.20,20.0)],[(3166.5,1692.2)]),
 ('Q107','GND',[(2,3166.50,1008.20,3166.50,988.20,20.0)],[(3166.5,988.2)]),
 ('R202','+VLED',[(2,2985.30,559.00,2989.30,539.00,20.0)],[(2989.3,539.0)]),
]
rec={'board':board,'deleted':[],'written_segs':[],'written_vias':[],'failed':[],'clusters':[],'skipped':['R175 +VLED pad (3221.3,1483) no same-layer exit / no legal new hole']}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b04r8-r31'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r31_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r31_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    lines=snap0['copper']['lines']
    delids=[]
    for (lay,x1,y1,x2,y2) in DEL_COORDS:
        hits=[]
        for l in lines:
            lx1,ly1,lx2,ly2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
            if l.get('layer')==lay and abs(lx1-x1)<0.6 and abs(ly1-y1)<0.6 and abs(lx2-x2)<0.6 and abs(ly2-y2)<0.6:
                hits.append(str(l.get('primitiveId') or ''))
        if len(hits)!=1:
            rec['error']='del coord (%s,%.1f,%.1f) hits=%d'%(lay,x1,y1,len(hits)); log(rec['error'])
            json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r31_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r31_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B04R-8_r31_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d del=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias']),len(rec['deleted'])))
