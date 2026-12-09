#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13 r38（持edalock）：L18 +VLED定义POUR6未材料化 -> 删该定义并用pour-fit重建。
现场核: pour-list中(18,+VLED)恰1个且primitiveId==8f7b766bd6038300, 否则ABORT。
删后 pour-fit L18 +VLED inset20 -> pour-rebuild x2 -> save -> 原生DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B13_r38_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B13_LUT_REF'
TARGET='8f7b766bd6038300'
rec={'board':board,'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b13-r38'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B13_r38_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B13_r38_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    rc,so=PF.call(['pcb','pour-list']+base,900)
    rows=(PF.jl(so) or {}).get('result',{}).get('pours') or []
    hits=[r for r in rows if int(r.get('layer') or 0)==18 and (r.get('net') or '')=='+VLED']
    rec['target_hits']=[{'pid':r.get('primitiveId'),'name':r.get('pourName')} for r in hits]
    log('L18+VLED hits=%s'%rec['target_hits'])
    if len(hits)!=1 or str(hits[0].get('primitiveId') or '')!=TARGET:
        rec['error']='target mismatch, abort'
        json.dump(rec,open('.work_route_20261205/bridge/B13_r38_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT target'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    rc,so=PF.call(['pcb','pour-delete','--ids',TARGET]+base,900)
    log('pour-delete rc=%d tail=%s'%(rc,(so or '')[-200:]))
    rec['delete_rc']=rc
    if rc!=0:
        rec['error']='pour-delete failed'
    else:
        rc,so=PF.call(['pcb','pour-fit','--net','+VLED','--layer','18','--inset','20']+base,900)
        log('pour-fit rc=%d tail=%s'%(rc,(so or '')[-400:]))
        rec['fit_rc']=rc
        if rc!=0:
            rec['error']='pour-fit failed'; rec['failed'].append('pour-fit')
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r38_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias']); rec['npoured']=len(snap.get('poured') or [])
            log('snap saved lines=%d vias=%d poured=%d'%(rec['nlines'],rec['nvias'],rec['npoured']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B13_r38_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE before=%s after=%s err=%s poured=%s'%(rec.get('before_counts'),rec.get('after_counts'),rec.get('error'),rec.get('npoured')))
