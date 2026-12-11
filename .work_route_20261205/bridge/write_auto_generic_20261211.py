#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用AUTO补布写入: rip指定网(可空) -> 现场复验 -> PF.write_copper。
用法: EDA_WINDOW=<id> python write_auto_generic_20261211.py <board> <sols.json> <ripNetsCommaOrEmpty>"""
import json, os, sys, time, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
import exact_clr as E
from edalock import eda_lock
board=sys.argv[1]; sols=json.load(open(sys.argv[2],encoding='utf-8'))
ripnets=[x for x in sys.argv[3].split(',') if x] if len(sys.argv)>3 else []
with eda_lock(timeout=3600, tag='auto-write'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,board,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    for net in ripnets:
        rc,so=PF.call(['pcb','rip-up','--net',net]+base,900)
        print('rip',net,'rc',rc,flush=True); assert rc==0
    if ripnets: print('save_ok',PF.save_ok(base),flush=True)
    raw=PF.snapshot(base); PF.set_bounds(raw)
    dd=E.build(raw)
    plans=[]; allvias=[(float(v['x']),float(v['y'])) for v in raw['copper']['vias']]
    for net,sol in sols.items():
        for ln in sol['lines']:
            bad=E.seg_bad(dd,net,int(ln['Layer']),ln['X1'],ln['Y1'],ln['X2'],ln['Y2'],extra=0.5)
            print(net,'seg L',ln['Layer'],'bad=',str(bad)[:120] if bad else 'OK',flush=True); assert not bad
        for vx,vy in sol['vias']:
            bad=E.via_bad(dd,net,vx,vy,extra=0.5)
            print(net,'via',(vx,vy),'bad=',str(bad)[:120] if bad else 'OK',flush=True); assert not bad
            for (ax,ay) in allvias: assert math.hypot(vx-ax,vy-ay)>=11.81, f'hole-hole {(vx,vy)} vs {(ax,ay)}'
            allvias.append((vx,vy))
        plans.append({'net':net,'lines':sol['lines'],'vias':[tuple(v) for v in sol['vias']]})
        PF.add_to_model(dd,net,sol['lines'],sol['vias'])
    nl,nv=PF.write_copper(base,plans)
    print('written',nl,nv,flush=True)
    print('save_ok2',PF.save_ok(base),flush=True)
print('DONE')
