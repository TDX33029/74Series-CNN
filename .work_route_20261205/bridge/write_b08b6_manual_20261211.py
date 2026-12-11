#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写入B08b6手动搜索解出的2条padlink(写前用现场快照复验几何)。用法: EDA_WINDOW=<id> python write_b08b6_manual_20261211.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
import exact_clr as E
from edalock import eda_lock
board='B08A_FC1_b6'
sols=json.load(open(ROOT+'/.work_route_20261205/bridge/B08b6_manual_solutions_20261211.json',encoding='utf-8'))
stuck={p['suf']:p for p in json.load(open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\b08b6_stuck_pads.json',encoding='utf-8'))}
with eda_lock(timeout=3600, tag='b08b6-manual-write'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    raw=PF.snapshot(base); PF.set_bounds(raw)
    PF.FILLS=PF.fills.load(json.dumps({'result':{'poured':raw.get('poured') or []}})); PF.build_main()
    dd=E.build(raw)
    chansuf={c.get('designator') for c in raw['components']}
    plans=[]
    for suf,sol in sols.items():
        net=stuck[suf]['net']
        peer=sol.get('peer','')
        peerdes=peer.rsplit('_',1)[0]
        assert peerdes in chansuf, f'peer comp missing {peer}'
        for ln in sol['lines']:
            bad=E.seg_bad(dd,net,int(ln['Layer']),ln['X1'],ln['Y1'],ln['X2'],ln['Y2'],extra=PF.MARGIN)
            print(suf,'seg L',ln['Layer'],'bad=',bad,flush=True)
            assert not bad, f'seg_bad {suf} {ln}'
        plans.append({'net':net,'lines':sol['lines'],'vias':sol.get('vias') or []})
        print(suf,'-> peer',peer,'net',net,'OK to write',flush=True)
    nl,nv=PF.write_copper(base,plans)
    print('written lines',nl,'vias',nv,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
print('DONE')
