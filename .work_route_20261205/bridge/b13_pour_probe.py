#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B13_LUT_REF'
out={'board':board}
with eda_lock(timeout=7200,tag='b13-pour-probe'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    rc,so=PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    out['open_rc']=rc
    out['ready']=PF.ready(base,pcb,proj,win)
    rc,so=PF.call(['pcb','pour-list']+base,900)
    out['pour_list_rc']=rc
    out['pour_list_tail']=(so or '')[-2000:]
    d=PF.jl(so) or {}
    rows=(d.get('result') or {}).get('pours') or []
    out['pours']=rows
    # also try poured-list if exists
    for cmd in [['pcb','poured-list']+base, ['pcb','pour-list','--json']+base]:
        rc2,so2=PF.call(cmd,900)
        out.setdefault('extra',[]).append({'cmd':cmd[:2],'rc':rc2,'tail':(so2 or '')[-1500:]})
json.dump(out,open('.work_route_20261205/bridge/B13_pour_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
for r in out.get('pours') or []:
    print(r)
print('tail:',out.get('pour_list_tail','')[-800:])
print('extra:',out.get('extra'))
