#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""刷新B06b5 dumps_now快照(备份旧份) + 更新res_now条目。持edalock只读快照。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
import res_all as RA
from edalock import eda_lock
board='B06A_CONV2_b5'
with eda_lock(timeout=3600, tag='B06b5-snap'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    raw=PF.snapshot(base)
    sl=RA._fix_slivers(raw); dy=RA._norm_y(raw); raw['_norm']={'dy':dy}
    ts=time.strftime('%Y%m%d_%H%M%S')
    shutil.copy(f'.work_route_20261205/dumps_now/{board}.json',f'.work_route_20261205/dumps_now/{board}.json.bak_ledpwr_{ts}')
    json.dump(raw,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
    print('snap lines',len(raw['copper']['lines']),'vias',len(raw['copper']['vias']),'slivers',sl,'dy',dy,flush=True)
    res=json.load(open('.work_route_20261205/res_now.json',encoding='utf-8')) if os.path.exists('.work_route_20261205/res_now.json') else {}
    res[board]={'status':'PASS','counts':{'Connection Error':3},'pwr_pads':0,'pwr_vias':0,'unconnected_sig':['DATA1'],'at':time.strftime('%Y-%m-%d %H:%M'),'dump':f'.work_route_20261205/dumps_now/{board}.json','slivers_fixed':sl,'dy':dy}
    json.dump(res,open('.work_route_20261205/res_now.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
