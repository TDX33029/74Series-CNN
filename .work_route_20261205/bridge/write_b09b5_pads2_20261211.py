#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B09b5: 写入31条电源焊盘多层A*连接(现场复验)。用法: EDA_WINDOW=<id> python write_b09b5_pads_20261211.py"""
import json, os, sys, time, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
import exact_clr as E
from edalock import eda_lock
board='B08A_FC1_b6'
sols=json.load(open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\b08b6_deep2_sols.json',encoding='utf-8'))
with eda_lock(timeout=7200, tag='b09b5-pads-write'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    raw=PF.snapshot(base); PF.set_bounds(raw)
    dd=E.build(raw)
    plans=[]; allvias=[(float(v['x']),float(v['y'])) for v in raw['copper']['vias']]
    for suf,sol in sols.items():
        net=sol['net']
        for ln in sol['lines']:
            bad=E.seg_bad(dd,net,int(ln['Layer']),ln['X1'],ln['Y1'],ln['X2'],ln['Y2'],extra=PF.MARGIN)
            assert not bad, f"{suf} seg bad {ln} {str(bad)[:150]}"
        for vx,vy in sol['vias']:
            bad=E.via_bad(dd,net,vx,vy,extra=PF.MARGIN)
            assert not bad, f"{suf} via bad {(vx,vy)} {str(bad)[:150]}"
            for (ax,ay) in allvias: assert math.hypot(vx-ax,vy-ay)>=11.81, f"{suf} hole-hole {(vx,vy)} vs {(ax,ay)}"
            allvias.append((vx,vy))
        plans.append({'net':net,'lines':sol['lines'],'vias':[tuple(v) for v in sol['vias']]})
        PF.add_to_model(dd,net,sol['lines'],sol['vias'])
        print(suf,net,'verified lines',len(sol['lines']),'vias',len(sol['vias']),flush=True)
    nl,nv=PF.write_copper(base,plans)
    print('written',nl,nv,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True)
    print('save_ok2',PF.save_ok(base),flush=True)
print('DONE')
