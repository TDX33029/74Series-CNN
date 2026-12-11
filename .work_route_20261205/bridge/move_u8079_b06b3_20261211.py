#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b3: U8079 左移25mil (中心x 3590->3565) 修板框间距4.5<11.8。只移动该件, 保存重读复核, 更新dumps_now。"""
import json, os, sys, time, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b3'; DES='U8079'; TX,TY=3565.0,2064.0
with eda_lock(timeout=3600, tag='move-u8079'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base)
    ts=time.strftime('%Y%m%d_%H%M%S')
    p=f'.work_route_20261205/dumps_now/{board}.json'
    if os.path.exists(p): shutil.copy(p,p+f'.bak_u8079_{ts}')
    cur={c.get('designator'):c for c in snap0['components']}
    cc=cur.get(DES)
    print('before center',cc.get('center'),'bbox',cc.get('bbox'),flush=True)
    rc,so=PF.call(['pcb','modify','--id',str(cc.get('primitiveId')),'--center','--x','%.2f'%TX,'--y','%.2f'%TY]+base,600)
    print('modify rc',rc,flush=True)
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base)
    cur={c.get('designator'):c for c in snap['components']}
    cc=cur.get(DES)
    bb=cc.get('bbox') or {}
    cx=(float(bb['minX'])+float(bb['maxX']))/2; cy=(float(bb['minY'])+float(bb['maxY']))/2
    maxx=max(float(pp['x'])+float(pp.get('width') or 0)/2 for pp in cc.get('pads') or [])
    print(f"after bbox_ctr=({cx:.2f},{cy:.2f}) pad_maxX={maxx:.2f} edge_dist={3937.008-maxx:.2f}",flush=True)
    bad=abs(cx-TX)>2 or abs(cy-TY)>2 or (3937.008-maxx)<11.8
    print('BAD' if bad else 'OK',flush=True)
    if not bad:
        json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
        print('dumps_now updated',flush=True)
    else:
        sys.exit(1)
print('DONE')
