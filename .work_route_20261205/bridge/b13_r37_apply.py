#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13 r37（持edalock）：补L18 +VLED铺铜(ensure_pours F1六层) + 写前/后原生DRC。
只补铺铜定义,不删线不打孔;补后重取快照定性残网。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B13_r37_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B13_LUT_REF'
rec={'board':board,'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b13-r37'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B13_r37_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B13_r37_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    rc,so=PF.call(['pcb','pour-list']+base,900)
    rows=(PF.jl(so) or {}).get('result',{}).get('pours') or []
    have={(int(r.get('layer') or 0),r.get('net')) for r in rows}
    rec['pours_before']=[list(x) for x in sorted(have,key=str)]
    log('pours_before %s'%rec['pours_before'])
    added=PF.ensure_pours(base,board)
    rec['added']=added; log('ensure_pours added=%d'%added)
    for i in range(2):
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400); log('pour#%d rc=%d'%(i+1,rc))
        if not PF.save_ok(base): rec['failed'].append('pour save fail'); break
    if not rec['failed']:
        d1=PF.drc_run(base)
        rec['after_counts']=counts(d1); rec['after_passed']=d1.get('passed') if isinstance(d1,dict) else None
        rec['conn_nets']=PF.conn_nets(d1)
        if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
        log('after counts=%s passed=%s conn=%s'%(rec['after_counts'],rec['after_passed'],rec['conn_nets']))
    try:
        snap=PF.snapshot(base); ts=time.strftime('%Y%m%d_%H%M%S')
        if snap and snap.get('copper') and snap['copper'].get('lines'):
            fn='.work_route_20261205/bridge/%s_snap_now.json'%board
            bak='.work_route_20261205/dumps_now/%s.json.bak_r37_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias']); rec['npoured']=len(snap.get('poured') or [])
            log('snap saved lines=%d vias=%d poured=%d'%(rec['nlines'],rec['nvias'],rec['npoured']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B13_r37_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE before=%s after=%s added=%s err=%s'%(rec.get('before_counts'),rec.get('after_counts'),rec.get('added'),rec.get('error')))
