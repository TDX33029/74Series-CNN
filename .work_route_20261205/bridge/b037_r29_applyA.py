#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 r29A（持edalock）：块A五簇（R4027/R4008/Q14/Q13/Q7）+删两+VLED stub。
删: e970fc454450903b(L18,+VLED stub) 与 6565d273(L1,+VLED stub, id以后缀为准现场核)。
写: R4027 H W10+新孔(3430,-1065) / R4008 HV W10压(3370,-2163) / Q14 V W20+新孔 / Q13 V W20+新孔 / Q7 HV W20压(3610,-2138.3)。
save+pour x2+DRC。ADDR7/R4029 残留另起二批。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B03-7_r29A_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B03-7_MEMORY'
DEL_PREF=['e970fc454450903b','6565d2734d370fa9']
CLUSTERS=[
 ('R4027','+VLED',[(2,3410.00,-1065.00,3430.00,-1065.00,10.0)],[(3430.0,-1065.0)]),
 ('R4008','+VLED',[(2,3410.00,-2285.00,3370.00,-2285.00,10.0),(2,3370.00,-2285.00,3370.00,-2163.00,10.0)],[]),
 ('Q14','GND',[(2,3602.40,-1252.60,3602.40,-1268.60,20.0)],[(3602.4,-1268.6)]),
 ('Q13','GND',[(2,3602.40,-1374.60,3602.40,-1390.60,20.0)],[(3602.4,-1390.6)]),
 ('Q7','GND',[(2,3602.40,-2106.60,3610.00,-2106.60,20.0),(2,3610.00,-2106.60,3610.00,-2138.30,20.0)],[]),
]
rec={'board':board,'deleted':[],'written_segs':[],'written_vias':[],'failed':[],'clusters':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b037-r29A'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-7_r29A_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B03-7_r29A_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    live={str(l.get('primitiveId') or '') for l in snap0['copper']['lines']}
    delids=[]
    for pref in DEL_PREF:
        hits=[i for i in live if i.startswith(pref)]
        if len(hits)!=1:
            rec['error']='del pref %s hits=%d'%(pref,len(hits)); log(rec['error'])
            json.dump(rec,open('.work_route_20261205/bridge/B03-7_r29A_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r29A_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B03-7_r29A_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d del=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias']),len(rec['deleted'])))
