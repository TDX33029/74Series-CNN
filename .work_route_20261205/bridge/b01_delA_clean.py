#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 方案A后清孤儿铜（一次性，持edalock）：删6个已删支路残留网的全部走线
（$1N2167/$1N2174/$1N2310/$1N2387/$1N2394/$1N2408，现场快照实测 0 焊盘共20段）。
写前快照核对集合一致才删；删后 save+pour-rebuild x2+原生DRC。
"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B01_SUPERVISOR'
ORPHANS={'$1N2167','$1N2174','$1N2310','$1N2387','$1N2394','$1N2408'}
rec={'board':board,'deleted_lines':[],'failed':[]}
with eda_lock(timeout=7200,tag='b01-delA-clean'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    if not n:
        rec['error']='文档未就绪'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_delA_clean.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    log('就绪（%d 个器件）'%n)
    snap0=PF.snapshot(base)
    # 现场核对：孤儿网焊盘数必须 0
    padcnt={}
    for c in snap0.get('components') or []:
        for p in c.get('pads') or []:
            padcnt[p.get('net')]=padcnt.get(p.get('net'),0)+1
    bad=[nt for nt in sorted(ORPHANS) if padcnt.get(nt,0)!=0]
    targets=[l for l in snap0['copper']['lines'] if (l.get('net') or '') in ORPHANS]
    log('孤儿网焊盘非零检查 bad=%s targets=%d 段'%(bad,len(targets)))
    if bad or len(targets)!=20:
        rec['error']='核对不符，中止 bad=%s n=%d'%(bad,len(targets))
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_delA_clean.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT',rec['error']); sys.exit(1)
    d0=PF.drc_run(base)
    def counts(d1):
        res=d1.get('result') if isinstance(d1,dict) else None
        return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
    rec['before_counts']=counts(d0); log('写前 DRC counts=%s'%rec['before_counts'])
    for l in targets:
        pid=str(l.get('primitiveId') or '')
        code="await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%pid
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted_lines'].append({'id':pid,'net':l.get('net'),'rc':rc})
        if rc!=0:
            rec['failed'].append({'id':pid[:8],'rc':rc})
            log(' del FAIL %s rc=%d'%(pid[:8],rc))
    log('deleted lines=%d failed=%d'%(len(rec['deleted_lines']),len(rec['failed'])))
    if rec['failed']:
        rec['error']='有失败 %d 项'%len(rec['failed'])
    elif not PF.save_ok(base):
        rec['error']='save 失败'
    else:
        log('save OK，pour-rebuild x2…')
        for i in range(2):
            rc,so=PF.call(['pcb','pour-rebuild']+base,2400); log(' pour-rebuild#%d rc=%d'%(i+1,rc))
            if not PF.save_ok(base): rec['error']='pour后save失败第%d轮'%(i+1); break
    if 'error' not in rec:
        d1=PF.drc_run(base)
        rec['after_counts']=counts(d1); rec['after_passed']=d1.get('passed') if isinstance(d1,dict) else None
        rec['conn_nets']=PF.conn_nets(d1)
        if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
        log('== 写后 DRC counts=%s passed=%s'%(rec['after_counts'],rec['after_passed']))
    try:
        snap=PF.snapshot(base); ts=time.strftime('%Y%m%d_%H%M%S')
        fn='.work_route_20261205/bridge/%s_snap_now.json'%board
        bak='.work_route_20261205/dumps_now/%s.json.bak_delAclean_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_delA_clean.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('after_counts'),'passed=',rec.get('after_passed'),'err=',rec.get('error'),'deleted=',len(rec.get('deleted_lines') or []),'failed=',len(rec.get('failed') or []))
