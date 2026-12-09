#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r11 整网重写探针（持edalock）：plan-apply 重写 +VLED 全网（原样几何），
验证官方引擎是否重建连通索引。stdout 全量落盘，失败不中断后续取证。"""
import json, os, sys, time, shutil
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work')); sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s): print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

board='B01_SUPERVISOR'
plan='.work_route_20261205/bridge/B01_SUPERVISOR_r11_vled_apply.json'
LAP='0=1,1=2,2=15,3=16,4=17,5=18'
rec={'board':board}
with eda_lock(timeout=7200,tag='b01-r11'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    log('project open rc=%d'%rc)
    n=PF.ready(base,pcb,proj,win)
    log('ready %d'%n)
    rc,so=PF.call(['pcb','save']+base,900); log('save rc=%d'%rc)
    rc,so=PF.call(['doc','reload']+base,900); log('reload rc=%d'%rc)
    rc,so=PF.call(['pcb','plan-apply','--plan',plan,'--project-uuid',proj,'--layer-map',LAP,'--passes','2','--doc',pcb,'--window',win],3600)
    rec['plan_apply_rc']=rc
    open('.work_route_20261205/bridge/B01_SUPERVISOR_r11_apply.txt','w',encoding='utf-8',errors='replace').write(so or '')
    log('plan-apply rc=%d (尾部300字) %s'%(rc,(so or '')[-300:].replace('\n',' ')))
    if rc!=0:
        rec['error']='plan-apply rc=%d，详见 r11_apply.txt'%rc
    else:
        rc2,so2=PF.call(['pcb','save']+base,900); log('save2 rc=%d'%rc2)
        for i in range(2):
            rc2,so2=PF.call(['pcb','pour-rebuild']+base,2400); log(' pour#%d rc=%d'%(i+1,rc2))
            if not PF.save_ok(base): rec['error']='pour后save失败'; break
    if 'error' not in rec:
        d1=PF.drc_run(base)
        res=d1.get('result') if isinstance(d1,dict) else None
        counts=(res.get('counts') if isinstance(res,dict) else None) or (d1.get('counts') if isinstance(d1,dict) else None) or {}
        rec['after_counts']=counts; rec['after_passed']=d1.get('passed') if isinstance(d1,dict) else None
        rec['conn_nets']=PF.conn_nets(d1)
        if isinstance(d1,dict): rec['violations']=d1.get('violations') or []
        log('== DRC counts=%s passed=%s'%(counts,rec['after_passed']))
    try:
        snap=PF.snapshot(base); ts=time.strftime('%Y%m%d_%H%M%S')
        fn='.work_route_20261205/bridge/%s_snap_now.json'%board
        bak='.work_route_20261205/dumps_now/%s.json.bak_r11_%s'%(board,ts)
        json.dump(snap,open(fn,'w',encoding='utf-8'),ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json'%board,bak); shutil.copy(fn,'.work_route_20261205/dumps_now/%s.json'%board)
        rec['dump_updated']=True; rec['nlines']=len(snap['copper']['lines'])
    except Exception as e:
        rec['dump_error']=str(e)
json.dump(rec,open('.work_route_20261205/bridge/B01_SUPERVISOR_r11_apply.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE counts=',rec.get('after_counts'),'err=',rec.get('error'))
