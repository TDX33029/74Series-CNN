#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b7恢复R1: 删除与移位焊盘冲突的3个原语(+VLED L2两段 x3597竖线 + GND孤儿过孔90cf7ab4),存盘并刷新快照。
用法: EDA_WINDOW=<id> python b06b7_qfix_delconf_20261212.py"""
import json, os, sys, time, shutil, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
BOARD='B06A_CONV2_b7'
DEL_LINES={'895ccfe79f19c0c2','abac9a9689336d93'}
DEL_VIA='90cf7ab4000da0cc'
with eda_lock(timeout=3600, tag='b06b7-qfix-delconf'):
    proj,pcb=PF.resolve(BOARD); win=PF.window(); print('win LOCKED',win,BOARD,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap0=PF.snapshot(base)
    lines={l['primitiveId']:l for l in snap0['copper']['lines']}
    vias={v['primitiveId']:v for v in snap0['copper']['vias']}
    for pid in DEL_LINES:
        l=lines.get(pid); assert l and l.get('net')=='+VLED' and int(l.get('layer'))==2,(pid,l)
        print('line to del:',pid,l,flush=True)
    v=vias.get(DEL_VIA); assert v and v.get('net')=='GND',v
    print('via to del:',v,flush=True)
    # safety: no pad center within 20mil of orphan via
    near=[]
    for c in snap0['components']:
        for p in c.get('pads') or []:
            if math.hypot(float(p['x'])-float(v['x']),float(p['y'])-float(v['y']))<20: near.append((c['designator'],p.get('padNumber')))
    print('pads near orphan via (<20mil):',near,flush=True); assert not near
    json.dump(snap0,open(f'C:/Users/Lenovo/AppData/Local/Temp/opencode/{BOARD}_preR1.json','w',encoding='utf-8'),ensure_ascii=False)
    for pid in sorted(DEL_LINES):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',"await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';"%pid],600)
        val=(PF.jl(so) or {}).get('result',{}).get('value')
        print(' del line',pid,val,flush=True); assert val=='ok'
    rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%DEL_VIA],600)
    val=(PF.jl(so) or {}).get('result',{}).get('value')
    print(' del via',DEL_VIA,val,flush=True); assert val=='ok'
    print('save_ok',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap=PF.snapshot(base)
    ids={l['primitiveId'] for l in snap['copper']['lines']}|{v['primitiveId'] for v in snap['copper']['vias']}
    assert not (DEL_LINES|{DEL_VIA}) & ids, 'delete did not take'
    print('deleted confirmed; lines',len(snap['copper']['lines']),'vias',len(snap['copper']['vias']),flush=True)
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{BOARD}.json'
    shutil.copy(p,p+f'.bak_qfixR1_{ts}')
    json.dump(snap,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated',flush=True)
print('DONE')
