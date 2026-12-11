#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b6 U16013_8: 平面层L17首段桥接写入(假设验证)。用法: EDA_WINDOW=<id> python write_b08b6_bridge1_20261211.py"""
import json, os, sys, time, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
import exact_clr as E
from edalock import eda_lock
board='B08A_FC1_b6'
bridge=json.load(open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\b08b6_bridge.json',encoding='utf-8'))['U16013_8']
with eda_lock(timeout=3600, tag='b08b6-bridge1'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    raw=PF.snapshot(base); PF.set_bounds(raw)
    dd=E.build(raw); net=bridge['net']
    for ln in bridge['lines']:
        bad=E.seg_bad(dd,net,int(ln['Layer']),ln['X1'],ln['Y1'],ln['X2'],ln['Y2'],extra=PF.MARGIN)
        print('seg bad=',bad,flush=True); assert not bad
    for vx,vy in bridge['vias']:
        bad=E.via_bad(dd,net,vx,vy,extra=PF.MARGIN)
        print('via bad=',bad,flush=True); assert not bad
    plans=[{'net':net,'lines':bridge['lines'],'vias':[tuple(v) for v in bridge['vias']]}]
    nl,nv=PF.write_copper(base,plans); print('written',nl,nv,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True)
    print('save_ok2',PF.save_ok(base),flush=True)
print('DONE')
