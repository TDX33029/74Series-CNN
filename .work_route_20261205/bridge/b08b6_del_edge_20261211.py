#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b6: 删除12条左板边+5V逃逸线(现场快照核验net/坐标后删)。用法: EDA_WINDOW=<id> python b08b6_del_edge_20261211.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B08A_FC1_b6'
IDS=['89d6476d32e09b56','0de2984da102396b','d138044ceb424a2e','c57e1402f38f9a4a','6a32b9282210b934','9e65e4f6179479dd','ae27a7c8d1060521','eea8ba055800ff45','4796a7bbfcefb986','039300da89ac91fd','37b1d8f425e88672','efebfec05d79bb02']
with eda_lock(timeout=1800, tag='b08b6-del-edge'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap=PF.snapshot(base)
    byid={str(l.get('primitiveId')):l for l in snap['copper']['lines']}
    for tid in IDS:
        o=byid.get(tid)
        assert o and (o.get('net') or '')=='+5V' and float(o['startX'])<50 and float(o['endX'])<50, (tid,o)
        print('verified',tid,o.get('net'),'L',o.get('layer'),(o.get('startX'),o.get('startY')),'->',(o.get('endX'),o.get('endY')),flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    for tid in IDS:
        v=ex("await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%tid)
        print(' del',tid,v,flush=True); assert v=='ok'
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True)
    print('save_ok2',PF.save_ok(base),flush=True)
print('DONE')
