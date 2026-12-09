#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-6 r27（持edalock）：6焊盘簇 + \$3N471东绕正交四段(删06a1184b)。
 C1 R4014(+VLED,L2) 北V(3458,-2024)->(3458,-2060) + H->(3474,-2060) W10 + 新孔(3474,-2060)落条目8
 C2 R3018(+VLED,L2) 北V(3458,-2216)->(3458,-2252) + H->(3474,-2252) W10 + 新孔落条目8
 C3 Q3013(GND,L2) H(3602.4,-2786.6)->(3610,-2786.6) + V->(3610,-2818.3) W20压既有孔
 C4 Q3015(GND,L2) H(3602.4,-2298.6)->(3600,-2298.6) + V->(3600,-2328.3) W20压既有孔
 C5 stub Q3013(L17)(3602.4,-2786.63)->(3610,-2786.63)->(3610,-2818.3) W20
 C6 stub Q3014(L17)(3602.4,-2420.63)->(3600,-2420.63)->(3600,-2328.3) W20
 C7 stub Q3009(L17)(3602.4,-2542.63)->(3590,-2542.63)->(3590,-2658.3) W20
 \$3N471 删旧斜线06a1184b 写东绕四段(H/45/V/H,W10)。
每簇先写段后下孔。save+pour x2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B03-6_r27_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B03-6_MEMORY'
OLD471='06a1184be1d4146c'
CLUSTERS=[
 ('C1_R4014','+VLED',[(2,3458.00,-2024.00,3458.00,-2060.00,10.0),(2,3458.00,-2060.00,3474.00,-2060.00,10.0)],[(3474.0,-2060.0)]),
 ('C2_R3018','+VLED',[(2,3458.00,-2216.00,3458.00,-2252.00,10.0),(2,3458.00,-2252.00,3474.00,-2252.00,10.0)],[(3474.0,-2252.0)]),
 ('C3_Q3013','GND',[(2,3602.40,-2786.60,3610.00,-2786.60,20.0),(2,3610.00,-2786.60,3610.00,-2818.30,20.0)],[]),
 ('C4_Q3015','GND',[(2,3602.40,-2298.60,3600.00,-2298.60,20.0),(2,3600.00,-2298.60,3600.00,-2328.30,20.0)],[]),
 ('C5_stub3013','GND',[(17,3602.40,-2786.63,3610.00,-2786.63,20.0),(17,3610.00,-2786.63,3610.00,-2818.30,20.0)],[]),
 ('C6_stub3014','GND',[(17,3602.40,-2420.63,3600.00,-2420.63,20.0),(17,3600.00,-2420.63,3600.00,-2328.30,20.0)],[]),
 ('C7_stub3009','GND',[(17,3602.40,-2542.63,3590.00,-2542.63,20.0),(17,3590.00,-2542.63,3590.00,-2658.30,20.0)],[]),
 ('C8_3N471','$3N471',[(2,3628.32,-2826.00,3652.00,-2826.00,10.0),(2,3652.00,-2826.00,3676.00,-2850.00,10.0),(2,3676.00,-2850.00,3676.00,-2865.37,10.0),(2,3676.00,-2865.37,3588.95,-2865.37,10.0)],[]),
]
rec={'board':board,'deleted':[],'written_segs':[],'written_vias':[],'failed':[],'clusters':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b036-r27'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-6_r27_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B03-6_r27_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    live={str(l.get('primitiveId') or '') for l in snap0['copper']['lines']}
    if OLD471 not in live:
        rec['error']='old471 missing on board, abort'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-6_r27_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT missing'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%OLD471
    rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
    rec['deleted'].append({'id':OLD471,'rc':rc}); log(' del old471 rc=%d'%rc)
    if rc!=0:
        rec['failed'].append({'del':OLD471,'tail':(so or '')[-300:]})
        rec['error']='del failed, write aborted'
    else:
        for (label,net,segs,holes) in CLUSTERS:
            cok=True
            for (lay,x1,y1,x2,y2,W) in segs:
                rc,so=PF.call(['pcb','track','--x1','%.2f'%x1,'--y1','%.2f'%y1,'--x2','%.2f'%x2,'--y2','%.2f'%y2,'--layer',str(lay),'--net',net,'--width','%.0f'%W]+base,600)
                if rc==0: rec['written_segs'].append([net,lay,x1,y1,x2,y2,W]); log(' track OK %s %s L%d W%.0f'%(label,net,lay,W))
                else:
                    cok=False; rec['failed'].append({'cluster':label,'seg':[net,lay,x1,y1,x2,y2,W],'tail':(so or '')[-300:]}); log(' track FAIL %s rc=%d'%(label,rc))
            if cok:
                for (hx,hy) in holes:
                    rc,so=PF.call(['pcb','via','--x','%.2f'%hx,'--y','%.2f'%hy,'--net',net,'--diameter','15.75','--hole','11.81']+base,600)
                    if rc==0: rec['written_vias'].append([net,hx,hy]); log(' via OK %s %s (%.2f,%.2f)'%(label,net,hx,hy))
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r27_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B03-6_r27_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s segs=%d vias=%d del=%d'%(rec.get('after_counts'),rec.get('error'),len(rec['written_segs']),len(rec['written_vias']),len(rec['deleted'])))
