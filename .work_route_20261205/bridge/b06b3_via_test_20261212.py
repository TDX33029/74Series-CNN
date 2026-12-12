#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b3诊断: 在J1_9焊盘中心打过孔(+VLED), 存盘重建后DRC看该脚是否连通。用法: EDA_WINDOW=<id> python b06b3_via_test_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='b06b3-via-test'):
    proj,pcb=PF.resolve('B06A_CONV2_b3'); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    rc,so=PF.call(['pcb','via','--x','918','--y','2913','--net','+VLED']+base,600)
    print('via rc',rc,(so or '')[-300:],flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True)
    print('save_ok2',PF.save_ok(base),flush=True)
print('DONE')
