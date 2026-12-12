#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b6: 删除最后1条边线Track与1孤立Via(快照核验)。用法: EDA_WINDOW=<id> python b08b6_del_edge2_20261211.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B08A_FC1_b6'
TRACK='6773d997186cc62a'; VIA='9892ee03d52f5fd5'
with eda_lock(timeout=1800, tag='b08b6-del-edge2'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap=PF.snapshot(base)
    ln=[l for l in snap['copper']['lines'] if str(l.get('primitiveId'))==TRACK]
    assert ln and (ln[0].get('net') or '')=='+5V', ln
    print('track verified:',ln[0].get('net'),(ln[0].get('startX'),ln[0].get('startY')),'->',(ln[0].get('endX'),ln[0].get('endY')),flush=True)
    vv=[v for v in snap['copper']['vias'] if str(v.get('primitiveId'))==VIA]
    assert vv and (vv[0].get('net') or '')=='+5V', vv
    print('via verified:',vv[0].get('net'),(vv[0].get('x'),vv[0].get('y')),flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    print('del track:',ex("await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%TRACK),flush=True)
    print('del via:',ex("await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%VIA),flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild',rc,flush=True)
    print('save_ok2',PF.save_ok(base),flush=True)
print('DONE')
