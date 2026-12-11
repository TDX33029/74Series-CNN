#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, shutil, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
import res_all as RA
from edalock import eda_lock
BOARDS=['B04R_CONV1-2','B09A_FC2_b5','B08A_FC1_b6','B06A_CONV2_b3','B06A_CONV2_b7']
def counts_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
def viols_of(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    if isinstance(res,dict) and ('violations' in res or 'counts' in res): return res.get('violations') or []
    return (d1.get('violations') or []) if isinstance(d1,dict) else []
out={}
with eda_lock(timeout=7200, tag='five-scan'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    cur=None
    for board in BOARDS:
        proj,pcb=PF.resolve(board)
        base=['--doc',pcb,'--project',proj,'--window',win]
        if proj!=cur:
            PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
            time.sleep(3); PF.open_doc_api(pcb,win); cur=proj
            w2=PF.window()
            if w2 and w2!=win: win=w2; base=['--doc',pcb,'--project',proj,'--window',win]; print('win refreshed',win,flush=True)
        n=PF.ready(base,pcb,proj,win)
        print(board,'ready',n,flush=True)
        snap=PF.snapshot(base)
        sl=RA._fix_slivers(snap); dy=RA._norm_y(snap); snap['_norm']={'dy':dy}
        ts=time.strftime('%Y%m%d_%H%M%S')
        p=f'.work_route_20261205/dumps_now/{board}.json'
        if os.path.exists(p): shutil.copy(p,p+f'.bak_five_{ts}')
        json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
        d0=PF.drc_run(base); vs=viols_of(d0); cnt=counts_of(d0)
        sig=sorted({v.get('net') for v in vs if v.get('rule')=='Connection Error' and v.get('net') and v.get('net') not in ('GND','+5V','+VLED')})
        gnd5=sum(1 for v in vs if v.get('rule')=='Connection Error' and v.get('net') in ('GND','+5V'))
        vled=sum(1 for v in vs if (v.get('net') or '')=='+VLED')
        # connector positions
        conn={}
        for c in snap['components']:
            if c.get('designator') in ('J1','J2','J3','J4'):
                bb=c.get('bbox') or {}
                conn[c.get('designator')]={'ctr':[round((float(bb['minX'])+float(bb['maxX']))/2,1),round((float(bb['minY'])+float(bb['maxY']))/2,1)] if bb else None,'layer':c.get('layer'),'rot':c.get('rotation')}
        by=collections.Counter((v.get('rule'),v.get('net')) for v in vs)
        out[board]={'proj':proj,'pcb':pcb,'counts':cnt,'sig_nets':sig,'gnd5v_conn':gnd5,'vled_conn':vled,'conn':conn,'nlines':len(snap['copper']['lines']),'nvias':len(snap['copper']['vias']),'ncomps':len(snap['components']),'by':[[str(k),c] for k,c in by.most_common(12)],'slivers':sl,'dy':dy}
        print(board,cnt,'sig',sig,'gnd5v',gnd5,'vled',vled,'conn',conn,flush=True)
        json.dump(out,open('.work_route_20261205/bridge/five_scan_20261211.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
