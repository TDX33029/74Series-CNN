#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b6: 两条A*路径终点向主铜环内深处延伸+落点过孔(现场复验后写)。用法: EDA_WINDOW=<id> python write_b08b6_extend_20261211.py"""
import json, os, sys, time, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
import exact_clr as E
from edalock import eda_lock
board='B08A_FC1_b6'
exts=json.load(open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\b08b6_extend.json',encoding='utf-8'))
with eda_lock(timeout=3600, tag='b08b6-extend'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    raw=PF.snapshot(base); PF.set_bounds(raw)
    PF.FILLS=PF.fills.load(json.dumps({'result':{'poured':raw.get('poured') or []}})); PF.build_main()
    dd=E.build(raw)
    plans=[]; allvias=[]
    bv=[(float(v['x']),float(v['y'])) for v in raw['copper']['vias']]
    for suf,e in exts.items():
        net=e['net']
        for ln in e['lines']:
            bad=E.seg_bad(dd,net,int(ln['Layer']),ln['X1'],ln['Y1'],ln['X2'],ln['Y2'],extra=PF.MARGIN)
            print(suf,'seg bad=',bad,flush=True); assert not bad
            assert PF.pour_ok(net,float(ln['X2']),float(ln['Y2']),layer=int(ln['Layer'])), f"{suf} endpoint not pour_ok"
        for vx,vy in e['vias']:
            bad=E.via_bad(dd,net,vx,vy,extra=PF.MARGIN)
            print(suf,'via bad=',bad,'pour_ok=',PF.pour_ok(net,vx,vy),flush=True); assert not bad
            for (ax,ay) in bv+allvias: assert math.hypot(vx-ax,vy-ay)>=11.81, f"{suf} hole-hole vs {(ax,ay)}"
            allvias.append((vx,vy))
        plans.append({'net':net,'lines':e['lines'],'vias':[tuple(v) for v in e['vias']]})
        PF.add_to_model(dd,net,e['lines'],e['vias'])
    nl,nv=PF.write_copper(base,plans)
    print('written',nl,nv,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True)
    print('save_ok2',PF.save_ok(base),flush=True)
print('DONE')
