#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06五板: 删除失效L18+VLED铺铜定义 -> pour-fit重建 -> rebuild -> 验证物化。用法: EDA_WINDOW=<id> python pour_recreate_b06_l18_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
BOARDS=['B06A_CONV2_b3','B06A_CONV2_b7','B06A_CONV2_b8','B06A_CONV2_b9','B06A_CONV2_b10']
with eda_lock(timeout=7200, tag='pour-recreate-l18'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    for board in BOARDS:
        proj,pcb=PF.resolve(board)
        base=['--doc',pcb,'--project',proj,'--window',win]
        PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
        time.sleep(3); PF.open_doc_api(pcb,win)
        print(board,'ready',PF.ready(base,pcb,proj,win),flush=True)
        rc,so=PF.call(['pcb','pour-list']+base,600)
        pours=((PF.jl(so) or {}).get('result') or {}).get('pours') or []
        l18=[p for p in pours if int(p.get('layer') or 0)==18 and p.get('net')=='+VLED']
        print(' existing:',[(p.get('net'),p.get('layer')) for p in pours],flush=True)
        assert len(l18)==1, l18
        pid=l18[0].get('primitiveId')
        rc,so=PF.call(['pcb','pour-delete','--ids',pid]+base,600)
        print(' delete L18 rc',rc,'pid',pid,flush=True); assert rc==0
        rc,so=PF.call(['pcb','pour-fit','--net','+VLED','--layer','18','--inset','20']+base,900)
        r=(PF.jl(so) or {}).get('result') or {}
        print(' fit rc',rc,'verified',r.get('verified'),'ok',r.get('ok'),flush=True)
        rc,so=PF.call(['pcb','pour-rebuild']+base,2400)
        print(' rebuild rc',rc,flush=True)
        print(' save_ok',PF.save_ok(base),flush=True)
        PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
        rc,so=PF.call(['pcb','poured-list']+base,900)
        d=PF.jl(so) or {}
        entries=((d.get('result') or {}).get('poured') or d.get('poured') or [])
        summ=[(e.get('net'),e.get('layer'),len(e.get('fills') or [])) for e in entries]
        print(' materialized pours:',summ,flush=True)
        assert any(n=='+VLED' and l==18 for n,l,_ in summ), summ
        snap=PF.snapshot(base)
        if snap and snap.get('components'):
            json.dump(snap,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
            print(' dims_now updated',flush=True)
print('DONE')
