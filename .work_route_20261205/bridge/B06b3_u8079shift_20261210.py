#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b3'
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2) if bb else (float(c.get('x') or 0),float(c.get('y') or 0))
with eda_lock(timeout=7200, tag='B06b3-u8079shift'):
    proj,pcb=PF.resolve(board); win=PF.window()
    base=['--doc',pcb,'--project',proj,'--window',win]
    common=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap=PF.snapshot(base)
    cur={c.get('designator'):c for c in snap['components']}
    c=cur.get('U8079'); cx,cy=ctr(c)
    print('U8079 before ctr',(round(cx,1),round(cy,1)),'rot',c.get('rotation'),flush=True)
    # rip U8079 nets
    nets=sorted({(p.get('net') or '') for p in c.get('pads') or [] if p.get('net') and (p.get('net') or '') not in ('GND','+5V','+VLED')})
    print('ripping nets',len(nets),flush=True)
    for net in nets:
        rc,so=PF.call(['pcb','rip-up','--net',net]+common,900)
        if rc!=0: print(' rip FAIL',net,rc,flush=True); sys.exit(1)
    PF.save_ok(base)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    snap=PF.snapshot(base); cur={c.get('designator'):c for c in snap['components']}; c=cur.get('U8079')
    pid=c.get('primitiveId')
    rc,so=PF.call(['pcb','modify','--id',str(pid),'--center','--x','%.2f'%(cx-20),'--y','%.2f'%cy]+base,600)
    print('center rc',rc,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    snap=PF.snapshot(base)
    json.dump(snap,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
    cur={c.get('designator'):c for c in snap['components']}
    cx2,cy2=ctr(cur.get('U8079'))
    print('U8079 after ctr',(round(cx2,1),round(cy2,1)),flush=True)
print('DONE')
