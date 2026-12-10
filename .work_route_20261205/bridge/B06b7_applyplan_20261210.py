#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b7装箱应用: rip信号铜(保留器件/铺铜定义) -> 逐件patch(layer/rot)+center到计划 -> save/reload -> bbox复核(连接器零位移)。持edalock。"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b7'
plan=json.load(open('.work_route_20261205/bridge/B06b7_pack_plan.json',encoding='utf-8'))
rec={'board':board}
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2) if bb else (float(c.get('x') or 0),float(c.get('y') or 0))
with eda_lock(timeout=14400, tag='B06b7-applyplan'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    common=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap0=PF.snapshot(base)
    ts=time.strftime('%Y%m%d_%H%M%S')
    shutil.copy(f'.work_route_20261205/dumps_now/{board}.json',f'.work_route_20261205/dumps_now/{board}.json.bak_pack_{ts}')
    json.dump(snap0,open('.work_route_20261205/bridge/B06b7_snap_before_pack.json','w',encoding='utf-8'),ensure_ascii=False)
    conn_before={d:ctr(c) for d,c in ((c.get('designator'),c) for c in snap0['components']) if d in ('J1','J2','J3','J4')}
    conn_layer={d:c.get('layer') for d,c in ((c.get('designator'),c) for c in snap0['components']) if d in ('J1','J2','J3','J4')}
    print('conn before:',conn_before,conn_layer,flush=True)
    # rip signal nets only (keep power pours definitions; rip-up per net for signal nets present)
    nets=sorted({(l.get('net') or '') for l in snap0['copper']['lines'] if (l.get('net') or '') and (l.get('net') or '') not in ('GND','+5V','+VLED')})
    print('ripping signal nets:',len(nets),flush=True)
    for net in nets:
        rc,so=PF.call(['pcb','rip-up','--net',net]+common,900)
        if rc!=0:
            print(' rip-up FAIL',net,'rc',rc,(so or '')[-160:],flush=True); rec['error']='rip-up fail %s'%net; json.dump(rec,open('.work_route_20261205/bridge/B06b7_applyplan_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    print('save_ok after rip:',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    # remove power stitch tracks/vias too (they will be redone by PF after routing): rip power nets' tracks/vias via rip-up as well
    for net in ('GND','+5V','+VLED'):
        rc,so=PF.call(['pcb','rip-up','--net',net]+common,900)
        print(' rip power',net,'rc',rc,flush=True)
    PF.save_ok(base)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    snap=PF.snapshot(base)
    print('after rip lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
    cur={c.get('designator'):c for c in snap['components']}
    fails=[]
    for des in sorted(plan.keys()):
        pl=plan[des]; cc=cur.get(des)
        if not cc: fails.append((des,'missing')); continue
        pid=cc.get('primitiveId')
        need={}
        if int(pl['layer'])!=int(cc.get('layer') or 0): need['layer']=int(pl['layer'])
        if int(pl['rot'])%360!=int(round(float(cc.get('rotation') or 0)))%360: need['rotation']=int(pl['rot'])
        if need:
            rc,so=PF.call(['pcb','modify','--id',str(pid),'--patch',json.dumps(need)]+base,600)
            if rc!=0: fails.append((des,'patch',need,rc)); continue
        rc,so=PF.call(['pcb','modify','--id',str(pid),'--center','--x','%.2f'%pl['x'],'--y','%.2f'%pl['y']]+base,600)
        if rc!=0: fails.append((des,'center',rc,(so or '')[-160:]))
        if len(fails)%20==0 and fails: print(' fails so far',fails[-3:],flush=True)
    print('apply fails:',fails[:10],'count',len(fails),flush=True); rec['fails']=fails
    print('save_ok',PF.save_ok(base),flush=True)
    cur=None
    for attempt in range(2):
        PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
        snap=PF.snapshot(base)
        if snap and snap.get('components'): cur={c.get('designator'):c for c in snap['components']}; break
    bad=[]
    for des,pl in plan.items():
        cc=cur.get(des) if cur else None
        if not cc: bad.append((des,'missing')); continue
        cx,cy=ctr(cc); d=math.hypot(cx-pl['x'],cy-pl['y'])
        if d>2.0 or int(cc.get('layer') or 0)!=int(pl['layer']) or int(round(float(cc.get('rotation') or 0)))%360!=int(pl['rot'])%360:
            bad.append((des,round(d,2),cc.get('layer'),cc.get('rotation')))
    print('verify bad:',bad[:20],'count',len(bad),flush=True)
    # connector zero-move check
    conn_bad=[]
    for des,(bx,by) in conn_before.items():
        cc=(cur or {}).get(des)
        if not cc: conn_bad.append((des,'missing')); continue
        cx,cy=ctr(cc); d=math.hypot(cx-bx,cy-by)
        if d>0.6 or cc.get('layer')!=conn_layer[des]: conn_bad.append((des,round(d,3),cc.get('layer'),conn_layer[des]))
    print('connector moved:',conn_bad,flush=True)
    rec['verify_bad']=bad; rec['conn_bad']=conn_bad
    if snap and snap.get('components'):
        json.dump(snap,open('.work_route_20261205/bridge/B06b7_snap_packed.json','w',encoding='utf-8'),ensure_ascii=False)
        if not bad and not conn_bad:
            shutil.copy('.work_route_20261205/bridge/B06b7_snap_packed.json',f'.work_route_20261205/dumps_now/{board}.json')
            print('dumps_now updated',flush=True)
    json.dump(rec,open('.work_route_20261205/bridge/B06b7_applyplan_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
