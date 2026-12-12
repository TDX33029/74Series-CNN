#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06五板补建L18 +VLED铺铜(缺失时pour-fit)并重建存盘。用法: EDA_WINDOW=<id> python pour_fix_b06_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
BOARDS=['B06A_CONV2_b3','B06A_CONV2_b7','B06A_CONV2_b8','B06A_CONV2_b9','B06A_CONV2_b10']
with eda_lock(timeout=7200, tag='pour-fix-b06'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    for board in BOARDS:
        proj,pcb=PF.resolve(board)
        base=['--doc',pcb,'--project',proj,'--window',win]
        PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
        time.sleep(3); PF.open_doc_api(pcb,win)
        n=PF.ready(base,pcb,proj,win); print(board,'ready',n,flush=True)
        rc,so=PF.call(['pcb','pour-list']+base,600)
        d=PF.jl(so) or {}
        pours=((d.get('result') or {}).get('pours') or [])
        have={int(p.get('layer') or 0):p.get('net') for p in pours}
        print(' ',board,'existing pours:',sorted(have.items()),flush=True)
        if have.get(18)=='+VLED':
            print('  L18 +VLED exists, skip fit',flush=True)
        else:
            rc,so=PF.call(['pcb','pour-fit','--net','+VLED','--layer','18','--inset','20']+base,900)
            r=(PF.jl(so) or {}).get('result') or {}
            print('  pour-fit rc',rc,'verified',r.get('verified'),r.get('ok'),flush=True)
            rc,so=PF.call(['pcb','pour-rebuild']+base,2400)
            print('  rebuild rc',rc,flush=True)
            print('  save_ok',PF.save_ok(base),flush=True)
            PF.call(['doc','reload','--doc',pcb,'--window',win],900); PF.open_doc_api(pcb,win); time.sleep(3)
            rc,so=PF.call(['pcb','pour-list']+base,600)
            d=PF.jl(so) or {}
            pours=((d.get('result') or {}).get('pours') or [])
            have={int(p.get('layer') or 0):p.get('net') for p in pours}
            print('  after pours:',sorted(have.items()),flush=True)
            assert have.get(18)=='+VLED' and len(have)==6, have
        snap=PF.snapshot(base)
        if snap and snap.get('components'):
            json.dump(snap,open(f'.work_route_20261205/dumps_now/{board}.json','w',encoding='utf-8'),ensure_ascii=False)
            print('  dims_now updated, poured entries:',len(snap.get('poured') or []),flush=True)
print('DONE')
