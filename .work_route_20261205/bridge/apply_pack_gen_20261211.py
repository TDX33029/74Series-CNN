#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用装箱应用: rip全部铜 -> 逐件patch+center -> save/reload -> bbox复核(连接器零位移)。用法: python apply_pack_gen_20261211.py <board> <plan.json>"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board=sys.argv[1]; plan=json.load(open(sys.argv[2],encoding='utf-8'))
rec={'board':board}
def ctr(c):
    bb=c.get('bbox') or {}
    return ((float(bb['minX'])+float(bb['maxX']))/2,(float(bb['minY'])+float(bb['maxY']))/2) if bb else (float(c.get('x') or 0),float(c.get('y') or 0))
CONNS=('J1','J2','J3','J4','J20801','J20001')
with eda_lock(timeout=14400, tag='apply-pack'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    common=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    n=PF.ready(base,pcb,proj,win); print('ready',n,flush=True)
    snap0=PF.snapshot(base)
    ts=time.strftime('%Y%m%d_%H%M%S')
    p=f'.work_route_20261205/dumps_now/{board}.json'
    if os.path.exists(p): shutil.copy(p,p+f'.bak_pack_{ts}')
    json.dump(snap0,open(f'.work_route_20261205/bridge/{board}_snap_before_pack.json','w',encoding='utf-8'),ensure_ascii=False)
    conn_before={c.get('designator'):ctr(c) for c in snap0['components'] if c.get('designator') in CONNS}
    conn_layer={c.get('designator'):c.get('layer') for c in snap0['components'] if c.get('designator') in CONNS}
    conn_rot={c.get('designator'):c.get('rotation') for c in snap0['components'] if c.get('designator') in CONNS}
    print('conn before:',conn_before,conn_layer,flush=True)
    rc,so=PF.call(['pcb','rip-up']+common,1800)
    print('rip-all rc',rc,flush=True)
    if rc!=0: rec['error']='rip fail'; json.dump(rec,open(f'.work_route_20261205/bridge/{board}_applyplan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1); sys.exit(1)
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(2)
    snap=PF.snapshot(base)
    print('after rip lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
    cur={c.get('designator'):c for c in snap['components']}
    fails=[]
    for des in sorted(plan.keys()):
        if des in CONNS: continue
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
    print('apply fails:',fails[:10],'count',len(fails),flush=True); rec['fails']=fails
    print('save_ok',PF.save_ok(base),flush=True)
    cur=None
    for attempt in range(2):
        PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
        snap=PF.snapshot(base)
        if snap and snap.get('components'): cur={c.get('designator'):c for c in snap['components']}; break
    bad=[]
    for des,pl in plan.items():
        if des in CONNS: continue
        cc=(cur or {}).get(des)
        if not cc: bad.append((des,'missing')); continue
        cx,cy=ctr(cc); d=math.hypot(cx-pl['x'],cy-pl['y'])
        if d>2.0 or int(cc.get('layer') or 0)!=int(pl['layer']) or int(round(float(cc.get('rotation') or 0)))%360!=int(pl['rot'])%360:
            bad.append((des,round(d,2)))
    print('verify bad:',bad[:20],'count',len(bad),flush=True)
    conn_bad=[]
    for des,(bx,by) in conn_before.items():
        cc=(cur or {}).get(des)
        if not cc: conn_bad.append((des,'missing')); continue
        cx,cy=ctr(cc); d=math.hypot(cx-bx,cy-by)
        if d>0.6 or cc.get('layer')!=conn_layer[des] or int(round(float(cc.get('rotation') or 0)))%360!=int(round(float(conn_rot[des] or 0)))%360: conn_bad.append((des,round(d,3)))
    print('connector moved:',conn_bad,flush=True)
    rec['verify_bad']=bad; rec['conn_bad']=conn_bad
    if snap and snap.get('components'):
        json.dump(snap,open(f'.work_route_20261205/bridge/{board}_snap_packed.json','w',encoding='utf-8'),ensure_ascii=False)
        if not bad and not conn_bad:
            shutil.copy(f'.work_route_20261205/bridge/{board}_snap_packed.json',f'.work_route_20261205/dumps_now/{board}.json')
            print('dumps_now updated',flush=True)
    json.dump(rec,open(f'.work_route_20261205/bridge/{board}_applyplan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
