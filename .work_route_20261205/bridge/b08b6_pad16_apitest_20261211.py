#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b6 U16016_16: 官方API画线对照实验(+5V L2 pad->1047,2043)后存盘。用法: EDA_WINDOW=<id> python b08b6_pad16_apitest_20261211.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B08A_FC1_b6'
with eda_lock(timeout=1800, tag='b08b6-api-test'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    code="var r=await eda.pcb_PrimitiveLine.create('+5V',2,1067,2023.1,1047,2043.1,6); return JSON.stringify({id:r&&r.getState_PrimitiveId?r.getState_PrimitiveId():String(r)});"
    rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
    v=(PF.jl(so) or {}).get('result',{}).get('value')
    print('api line result:',v,'rc',rc,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
print('DONE')
