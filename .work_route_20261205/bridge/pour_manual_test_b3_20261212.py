#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b3试手动L18+VLED多边形铺铜: 删旧定义 -> pour多边形 -> rebuild -> 查物化。用法: EDA_WINDOW=<id> python pour_manual_test_b3_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b3'
with eda_lock(timeout=3600, tag='pour-manual-test'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    rc,so=PF.call(['pcb','pour-list']+base,600)
    pours=((PF.jl(so) or {}).get('result') or {}).get('pours') or []
    l18=[p for p in pours if int(p.get('layer') or 0)==18]
    print('L18 defs:',[(p.get('net'),p.get('primitiveId')) for p in l18],flush=True)
    for p in l18:
        rc,so=PF.call(['pcb','pour-delete','--ids',p.get('primitiveId')]+base,600)
        print(' delete rc',rc,flush=True)
    pts='[[20,20],[3917,20],[3917,3208],[20,3208]]'
    rc,so=PF.call(['pcb','pour','--points',pts,'--net','+VLED','--layer','18','--name','POUR6']+base,900)
    r=(PF.jl(so) or {}).get('result') or {}
    print('manual pour rc',rc,'verified',r.get('verified'),'tail',(so or '')[-300:],flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400)
    print('rebuild rc',rc,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','poured-list']+base,900)
    d=PF.jl(so) or {}
    entries=((d.get('result') or {}).get('poured') or d.get('poured') or [])
    print('materialized:',[(e.get('net'),e.get('layer'),len(e.get('fills') or [])) for e in entries],flush=True)
print('DONE')
