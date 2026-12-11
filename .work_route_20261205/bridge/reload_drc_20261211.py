#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reload后新鲜DRC: EDA_WINDOW=<id> python reload_drc_20261211.py <board>"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board=sys.argv[1]
with eda_lock(timeout=3600, tag='reload-drc'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,board,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['doc','reload','--doc',pcb,'--window',win],900); print('reload rc',rc,flush=True)
    PF.open_doc_api(pcb,win); time.sleep(3)
    print('ready2',PF.ready(base,pcb,proj,win),flush=True)
    PF.focus()
    rc,so=PF.call(['pcb','drc','--json','--timeout','900']+base,1200)
    d=PF.jl(so); print('drc rc',rc,'ok',PF.drc_ok(d),flush=True)
    if PF.drc_ok(d):
        res=d.get('result') or d
        print('counts',res.get('counts'),flush=True)
        json.dump(d,open(f'.work_route_20261205/bridge/{board}_confirm_drc_20261211.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    else:
        print('tail',(so or '')[-400:],flush=True)
print('DONE')
