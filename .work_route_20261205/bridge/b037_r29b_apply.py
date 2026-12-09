#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 r29B（持edalock）：删新孔45ce1a18 + 删无头L18链5段(1c5d/fe5a/5032/15ec/6b25)。
ADDR7主干原样保留(删链后离线干净)。R4029焊盘保留待用户裁决(同层无出路)。save+pour x2+DRC。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

LOGF='.work_route_20261205/bridge/B03-7_r29B_apply.log'
LOG=[]
def log(s):
    LOG.append('[%s] %s'%(time.strftime('%H:%M:%S'),s))
    open(LOGF,'w',encoding='utf-8').write('\n'.join(LOG))

board='B03-7_MEMORY'
DEL_LINES=['1c5d2350abd14689','fe5ace3b7c5b6b36','5032c5e86039f6bc','15ec1aeb6dc73a3e','6b2509688460be35']
DEL_VIA_PREF='45ce1a1859371d9a'
rec={'board':board,'deleted_lines':[],'deleted_via':None,'failed':[]}
def counts(d1):
    res=d1.get('result') if isinstance(d1,dict) else None
    return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
with eda_lock(timeout=7200,tag='b037-r29B'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'; log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-7_r29B_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win); log('ready %s'%n)
    if not n:
        rec['error']='doc not ready'
        json.dump(rec,open('.work_route_20261205/bridge/B03-7_r29B_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    snap0=PF.snapshot(base)
    liveL={str(l.get('primitiveId') or '') for l in snap0['copper']['lines']}
    liveV={str(v.get('primitiveId') or '') for v in snap0['copper']['vias']}
    vh=[i for i in liveV if i.startswith(DEL_VIA_PREF)]
    missL=[i for i in DEL_LINES if i not in liveL]
    if missL or len(vh)!=1:
        rec['error']='targets missing lines=%s viahits=%d'%(missL,len(vh)); log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B03-7_r29B_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT missing'); sys.exit(1)
    d0=PF.drc_run(base)
    rec['before_counts']=counts(d0); log('before counts=%s'%rec['before_counts'])
    for oid in DEL_LINES:
        code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%oid
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted_lines'].append({'id':oid,'rc':rc}); log(' del line %s rc=%d'%(oid[:12],rc))
        if rc!=0: rec['failed'].append({'del_line':oid,'tail':(so or '')[-300:]})
    code="await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%vh[0]
    rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
    rec['deleted_via']={'id':vh[0],'rc':rc}; log(' del via %s rc=%d'%(vh[0][:12],rc))
    if rc!=0: rec['failed'].append({'del_via':vh[0],'tail':(so or '')[-300:]})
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
            bak='.work_route_20261205/dumps_now/%s.json.bak_r29B_%s'%(board,ts)
            json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
            shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak)
            shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
            rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines']); rec['nvias']=len(snap['copper']['vias'])
            log('snap saved lines=%d vias=%d'%(rec['nlines'],rec['nvias']))
        else:
            rec['dump_error']='empty snap, not overwritten'
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B03-7_r29B_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE after=%s err=%s dellines=%d delvia=%s'%(rec.get('after_counts'),rec.get('error'),len(rec['deleted_lines']),(rec.get('deleted_via') or {}).get('rc')))
