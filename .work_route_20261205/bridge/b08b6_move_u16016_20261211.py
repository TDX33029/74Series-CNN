#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b6: 移动U16016到(3330,2530)使pin16落入+5V主铜环 + rip全铜 + 快照。
用法: EDA_WINDOW=<id> python b08b6_move_u16016_20261211.py"""
import json, os, sys, time, shutil, math, subprocess
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B08A_FC1_b6'; TX,TY=3330.0,2530.0
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2) if bb else (float(c.get('x') or 0),float(c.get('y') or 0))
# resolve current window from health (ignore stale env)
_env=dict(os.environ,MSYS_NO_PATHCONV='1'); _env.pop('EDA_WINDOW',None)
_r=subprocess.run(['easyeda','health'],capture_output=True,env=_env,timeout=180)
_d=PF.jl(_r.stdout.decode('utf-8',errors='replace'))
_ws=(_d.get('windows') or ((_d.get('found') or {}).get('raw') or {}).get('windows') or []) if _d else []
assert _ws, 'no window'
WIN=_ws[0]['windowId']; os.environ['EDA_WINDOW']=WIN
print('resolved window:',WIN,flush=True)
with eda_lock(timeout=3600, tag='b08b6-move-u16016'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    assert win==WIN
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base); cur0={c.get('designator'):c for c in snap0['components']}
    conn0={k:ctr(cur0[k]) for k in cur0 if k.startswith('J')}
    cc=cur0['U16016']
    print('U16016 before ctr',ctr(cc),'rot',cc.get('rotation'),flush=True)
    rc,so=PF.call(['pcb','modify','--id',str(cc.get('primitiveId')),'--center','--x','%.2f'%TX,'--y','%.2f'%TY]+base,600)
    print('move rc',rc,flush=True); assert rc==0
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','rip-up','--doc',pcb,'--project',proj,'--window',win],1800)
    print('rip rc',rc,flush=True); assert rc==0
    print('save_ok rip',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base); cur={c.get('designator'):c for c in snap['components']}
    cx,cy=ctr(cur['U16016'])
    print('U16016 after ctr',(round(cx,1),round(cy,1)),'dist to target',round(math.hypot(cx-TX,cy-TY),2),flush=True)
    assert math.hypot(cx-TX,cy-TY)<=2.0
    for k,(bx,by) in conn0.items():
        cx2,cy2=ctr(cur[k]); print(' conn',k,'moved',round(math.hypot(cx2-bx,cy2-by),3),flush=True)
        assert math.hypot(cx2-bx,cy2-by)<=0.6
    print('lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
    shutil.copy(p,p+f'.bak_move16_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated',flush=True)
print('DONE')
