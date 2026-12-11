#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B04R2-check'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    print('open:',ex('return String(await eda.dmt_Project.openProject("f915e75a7ef6476a9362d994bfcd2727"));'),flush=True)
    time.sleep(5)
    v=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {n:x.name,pcb:x.pcb&&x.pcb.uuid,sch:x.schematic&&x.schematic.uuid};}));')
    boards=json.loads(v)
    print('boards in proj:',len(boards),flush=True)
    for b in boards:
        if 'CONV1-2' in (b.get('n') or '') or b.get('pcb')=='f074cb0a973e01e5': print(' HIT',b,flush=True)
    # open by board_docs uuid and list components via pcblist
    proj,pcb=PF.resolve('B04R_CONV1-2')
    base=['--doc',pcb,'--project',proj,'--window',win]
    print('open_doc_api:',PF.open_doc_api(pcb,win),flush=True)
    time.sleep(2)
    n=PF.ready(base,pcb,proj,win); print('ready comps',n,flush=True)
    snap=PF.snapshot(base)
    print('snap comps',len(snap['components']),'lines',len(snap['copper']['lines']),flush=True)
    print('designators sample:',sorted([c.get('designator') for c in snap['components']])[:20],flush=True)
    json.dump(snap,open('.work_route_20261205/bridge/B04R2_snap_check.json','w',encoding='utf-8'),ensure_ascii=False)
print('DONE')
