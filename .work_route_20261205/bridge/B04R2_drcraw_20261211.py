#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B04R2-drcraw'):
    proj,pcb=PF.resolve('B04R_CONV1-2'); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win); PF.ready(base,pcb,proj,win)
    PF.focus()
    rc,so=PF.call(['pcb','drc','--json','--timeout','900']+base,1400)
    print('rc',rc,'len',len(so or ''),flush=True)
    print('HEAD:',(so or '')[:600].replace('\n',' | '),flush=True)
    print('TAIL:',(so or '')[-1200:].replace('\n',' | '),flush=True)
    json.dump({'rc':rc,'raw':(so or '')},open('.work_route_20261205/bridge/B04R2_drcraw.json','w',encoding='utf-8'),ensure_ascii=False)
print('DONE')
