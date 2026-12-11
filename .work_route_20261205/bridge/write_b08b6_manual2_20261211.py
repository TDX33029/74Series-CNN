#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写入B08b6多层A*解出的5条电源连接(写前现场复验+顺序插入校验)。用法: EDA_WINDOW=<id> python write_b08b6_manual2_20261211.py"""
import json, os, sys, time, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
import exact_clr as E
from edalock import eda_lock
board='B08A_FC1_b6'
sols=json.load(open(ROOT+'/.work_route_20261205/bridge/B08b6_manual_solutions2_20261211.json',encoding='utf-8'))
stuck={p['suf']:p for p in json.load(open(ROOT+'/.work_route_20261205/bridge/B08b6_stuck_pads_20261211.json',encoding='utf-8'))}
ORDER=['U9107_10','U16013_8','U9107_1','U16016_8','U16016_16']
with eda_lock(timeout=3600, tag='b08b6-manual2-write'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    raw=PF.snapshot(base); PF.set_bounds(raw)
    PF.FILLS=PF.fills.load(json.dumps({'result':{'poured':raw.get('poured') or []}})); PF.build_main()
    dd=E.build(raw)
    plans=[]; allvias=[]
    for suf in ORDER:
        sol=sols[suf]; net=stuck[suf]['net']
        for ln in sol['lines']:
            bad=E.seg_bad(dd,net,int(ln['Layer']),ln['X1'],ln['Y1'],ln['X2'],ln['Y2'],extra=PF.MARGIN)
            assert not bad, f"{suf} seg bad {ln} {str(bad)[:200]}"
        for vx,vy in sol.get('vias') or []:
            bad=E.via_bad(dd,net,vx,vy,extra=PF.MARGIN)
            assert not bad, f"{suf} via bad {(vx,vy)} {str(bad)[:200]}"
            for (ax,ay) in allvias: assert math.hypot(vx-ax,vy-ay)>=11.81, f"{suf} hole-hole {(vx,vy)} vs {(ax,ay)}"
        plans.append({'net':net,'lines':sol['lines'],'vias':[tuple(v) for v in (sol.get('vias') or [])]})
        PF.add_to_model(dd,net,sol['lines'],sol.get('vias') or [])
        allvias+=[tuple(v) for v in (sol.get('vias') or [])]
        print(suf,net,'verified+queued lines',len(sol['lines']),'vias',len(sol.get('vias') or []),flush=True)
    nl,nv=PF.write_copper(base,plans)
    print('written lines',nl,'vias',nv,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
print('DONE')
