#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""删除B08b6手动写入时同坐标重复的过孔(每对留一删一, 现场快照核验后执行)。用法: EDA_WINDOW=<id> python dedup_b08b6_vias_20261211.py"""
import json, os, sys, time, collections, shutil
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B08A_FC1_b6'
DUPS={(877.0,2283.1):'+5V',(907.0,2393.1):'+5V',(747.0,2563.1):'+5V',
      (3115.0,1524.2):'GND',(3275.0,1594.2):'GND',
      (1597.0,1983.4):'GND',(1747.0,2363.4):'GND',(2077.0,2523.4):'GND',
      (2165.0,2274.2):'GND',(2185.0,2454.2):'GND',
      (1040.6,926.0):'GND',(1230.6,496.0):'GND',(1620.6,166.0):'GND'}
with eda_lock(timeout=3600, tag='b08b6-dedup-via'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win LOCKED',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    snap=PF.snapshot(base)
    bycoord=collections.defaultdict(list)
    for v in snap['copper']['vias']:
        bycoord[(round(float(v['x']),2),round(float(v['y']),2))].append(v)
    todel=[]
    for coord,net in DUPS.items():
        vs=bycoord.get(coord) or []
        ok=[v for v in vs if (v.get('net') or '')==net]
        print(coord,net,'vias_found',len(vs),'net_match',len(ok),[v.get('primitiveId') for v in vs],flush=True)
        assert len(vs)==2 and len(ok)==2, f'coord group mismatch {coord} {vs}'
        todel.append(str(sorted(ok,key=lambda z:str(z.get('primitiveId')))[1].get('primitiveId')))
    print('to delete',len(todel),flush=True)
    for tid in todel:
        rc,so=PF.call(['debug','exec','--window',win,'--code',"await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';"%tid],600)
        val=(PF.jl(so) or {}).get('result',{}).get('value')
        print(' del',tid,'value',val,flush=True)
        assert val=='ok'
    print('save_ok',PF.save_ok(base),flush=True)
    rc,so=PF.call(['pcb','pour-rebuild']+base,2400); print('rebuild rc',rc,flush=True)
    print('save_ok2',PF.save_ok(base),flush=True)
    PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
    snap2=PF.snapshot(base)
    by2=collections.defaultdict(list)
    for v in snap2['copper']['vias']: by2[(round(float(v['x']),2),round(float(v['y']),2))].append(v)
    bad=[c for c in DUPS if len(by2.get(c) or [])!=1]
    print('post-check coords not exactly1:',bad,flush=True)
    assert not bad
    ts=time.strftime('%Y%m%d_%H%M%S'); p=f'.work_route_20261205/dumps_now/{board}.json'
    if os.path.exists(p): shutil.copy(p,p+f'.bak_dedup_{ts}')
    json.dump(snap2,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('dumps_now updated, vias now',len(snap2['copper']['vias']),flush=True)
print('DONE')
