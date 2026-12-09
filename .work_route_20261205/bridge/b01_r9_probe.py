#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r9 探针（一次性，持edalock）：API 直写一条与 1058c3ae 同几何线段（端点浮点全等），
看原生是否认连。写后 save+pour-rebuild x2+原生DRC；若连上则该法可批量（删旧线+API重画）。"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B01_SUPERVISOR'
rec={'board':board,'written':[],'failed':[]}
with eda_lock(timeout=7200,tag='b01-r9probe'):
    proj,pcb=PF.resolve(board); win=PF.window()
    if not win:
        rec['error']='window None'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r9_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT win None'); sys.exit(1)
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    if not n:
        rec['error']='文档未就绪'
        json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r9_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('ABORT doc'); sys.exit(1)
    log('就绪（%d 个器件）'%n)
    d0=PF.drc_run(base)
    def counts(d1):
        res=d1.get('result') if isinstance(d1,dict) else None
        return (res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
    rec['before_counts']=counts(d0); log('写前 DRC counts=%s'%rec['before_counts'])
    # API 直写：eda.pcb_PrimitiveLine.create(net, layer, x1,y1,x2,y2, width)
    code=("var r = await eda.pcb_PrimitiveLine.create('+VLED', 17, 3150, -1938.35, 3150, -1968.35, 6);"
          "return JSON.stringify(r);")
    rc,so=PF.call(['debug','exec','--window',win,'--code',code],600)
    log('api create rc=%d out=%s'%(rc,(so or '')[-300:]))
    rec['written'].append({'via_api':rc,'tail':(so or '')[-300:]})
    if rc!=0: rec['failed'].append({'api_create_rc':rc})
    if rec['failed']:
        rec['error']='API直写失败'
    elif not PF.save_ok(base):
        rec['error']='save 失败'
    else:
        log('save OK，pour-rebuild x2…')
        for i in range(2):
            rc2,so2=PF.call(['pcb','pour-rebuild']+base,2400); log(' pour-rebuild#%d rc=%d'%(i+1,rc2))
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
        bak='.work_route_20261205/dumps_now/%s.json.bak_r9_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r9_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE',rec.get('after_counts'),'passed=',rec.get('after_passed'),'err=',rec.get('error'))
