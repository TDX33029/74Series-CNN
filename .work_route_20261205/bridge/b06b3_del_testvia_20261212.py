#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b3: 删除J1_9测试过孔39a03557633c1c1c(快照核验后删)。用法: EDA_WINDOW=<id> python b06b3_del_testvia_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
VID='39a03557633c1c1c'
with eda_lock(timeout=1800, tag='b06b3-del-testvia'):
    proj,pcb=PF.resolve('B06A_CONV2_b3'); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap=PF.snapshot(base)
    vv=[v for v in snap['copper']['vias'] if str(v.get('primitiveId'))==VID]
    assert vv and (vv[0].get('net') or '')=='+VLED' and abs(float(vv[0]['x'])-918)<3 and abs(float(vv[0]['y'])-2913)<3, vv
    print('verified test via:',vv[0],flush=True)
    rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%VID],600)
    print('delete:',(PF.jl(so) or {}).get('result',{}).get('value'),flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
print('DONE')
