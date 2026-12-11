#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b8: 应用6颗IC小挪位(修TH-TH焊盘间距) + rip全铜 + 快照更新。用法: EDA_WINDOW=<id> python b06b8_nudge_apply_20261211.py"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b8'
NUD=json.load(open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\b06b8_nudges_final.json',encoding='utf-8'))
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2) if bb else (float(c.get('x') or 0),float(c.get('y') or 0))
with eda_lock(timeout=3600, tag='b06b8-nudge'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base)
    cur0={c.get('designator'):c for c in snap0['components']}
    conn0={k:ctr(cur0[k]) for k in ('J1','J2','J3','J4')}
    for ref,xy in NUD.items():
        cc=cur0.get(ref); assert cc, ref
        rc,so=PF.call(['pcb','modify','--id',str(cc.get('primitiveId')),'--center','--x','%.2f'%xy['x'],'--y','%.2f'%xy['y']]+base,600)
        print(' move',ref,'rc',rc,flush=True); assert rc==0
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','rip-up','--doc',pcb,'--project',proj,'--window',win],1800)
    print('rip rc',rc,flush=True); assert rc==0
    print('save_ok rip',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base); cur={c.get('designator'):c for c in snap['components']}
    bad=[]
    for ref,xy in NUD.items():
        cx,cy=ctr(cur[ref]); d=math.hypot(cx-xy['x'],cy-xy['y'])
        if d>2.0: bad.append((ref,round(d,2)))
    print('nudge verify bad:',bad,flush=True)
    for k in ('J1','J2','J3','J4'):
        cx,cy=ctr(cur[k]); bx,by=conn0[k]
        print(' conn',k,'moved',round(math.hypot(cx-bx,cy-by),3),flush=True)
        assert math.hypot(cx-bx,cy-by)<=0.6
    print('lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
    assert not bad
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
    shutil.copy(p,p+f'.bak_nudge_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated',flush=True)
print('DONE')
