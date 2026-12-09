#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 方案A删除（一次性，持edalock）：删 6 路封死LED支路共18件。
删除集来自 B01_SUPERVISOR_delA_record.json（备份在 _predeleteA_*.json）。
步骤：开工程->ready->现场快照核对18件都在->写前DRC->逐件 PrimitiveComponent.delete
->save->pour-rebuild x2->写后DRC->新快照落盘。任一失败记 rec 并落盘，不自动回滚（已存盘）。
"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B01_SUPERVISOR'
record=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_delA_record.json',encoding='utf-8'))
dels=[d for d in record['deletes'] if d.get('designator')!='---']
assert len(dels)==18, len(dels)
rec={'board':board,'backup':record.get('backup'),'deleted':[],'failed':[]}
with eda_lock(timeout=7200,tag='b01-delA'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    if not n:
        rec['error']='文档未就绪'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_delA_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    log('就绪（%d 个器件）'%n)
    snap0=PF.snapshot(base)
    bydes={}
    for c in snap0.get('components') or []:
        bydes.setdefault(c.get('designator'),[]).append(c)
    missing=[]
    idmap={}
    for d in dels:
        cs=bydes.get(d['designator']) or []
        if len(cs)!=1:
            missing.append((d['designator'],len(cs))); continue
        pid=str(cs[0].get('primitiveId') or '')
        if not pid: missing.append((d['designator'],'no-pid')); continue
        idmap[d['designator']]=pid
    if missing:
        rec['error']='现场核对失败，中止删除：%s'%missing
        log(rec['error'])
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_delA_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT',rec['error']); sys.exit(1)
    log('现场核对 18/18 在')
    d0=PF.drc_run(base)
    def counts(d1):
        res=d1.get('result') if isinstance(d1,dict) else None
        return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
    rec['before_counts']=counts(d0); log('写前 DRC counts=%s'%rec['before_counts'])
    for d in dels:
        pid=idmap[d['designator']]
        code="await eda.pcb_PrimitiveComponent.delete('%s'); return 'ok';"%pid
        rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
        rec['deleted'].append({'designator':d['designator'],'pid':pid,'rc':rc})
        if rc!=0:
            rec['failed'].append({'designator':d['designator'],'rc':rc,'tail':(so or '')[-200:]})
            log(' del FAIL %s rc=%d'%(d['designator'],rc))
    log('deleted=%d failed=%d'%(len(rec['deleted']),len(rec['failed'])))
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
        bak='.work_route_20261205/dumps_now/%s.json.bak_delA_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True
        rec['ncomp_after']=len(snap.get('components') or [])
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_delA_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('after_counts'),'passed=',rec.get('after_passed'),'err=',rec.get('error'),'deleted=',len(rec.get('deleted') or []),'failed=',len(rec.get('failed') or []),'ncomp=',rec.get('ncomp_after'))
