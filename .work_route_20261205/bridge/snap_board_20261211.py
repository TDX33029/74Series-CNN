#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读快照某板到dumps_now(备份旧)。用法: EDA_WINDOW=<id> python snap_board_20261211.py <board>"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board=sys.argv[1]
with eda_lock(timeout=1800, tag='snap-board'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap=PF.snapshot(base)
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
    if os.path.exists(p): shutil.copy(p,p+f'.bak_snap_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('saved',p,'comps',len(snap['components']),'lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
print('DONE')
