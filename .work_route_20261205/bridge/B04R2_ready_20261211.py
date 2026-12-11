#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B04R2-ready'):
    proj,pcb=PF.resolve('B04R_CONV1-2'); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3)
    print('open_doc_api:',PF.open_doc_api(pcb,win),flush=True)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    rc,so=PF.call(['pcb','list']+base,600)
    d=PF.jl(so) or {}
    comps=(d.get('result') or {}).get('components') or []
    print('pcb list comps',len(comps),[c.get('designator') for c in comps[:8]],flush=True)
    d0=PF.drc_run(base)
    res=d0.get('result') if isinstance(d0,dict) else None
    print('drc counts',(res.get('counts') if isinstance(res,dict) else None) or (d0.get('counts') if isinstance(d0,dict) else None),flush=True)
print('DONE')
