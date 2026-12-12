#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读: 对比B06b3/B09b5 stackup中17/18层条目 + L18 pour对象状态。用法: EDA_WINDOW=<id> python stackup_diag2_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='stackup-diag2'):
    win=PF.window(); print('win',win,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    for board in ['B06A_CONV2_b3','B09A_FC2_b5']:
        proj,pcb=PF.resolve(board)
        base=['--doc',pcb,'--project',proj,'--window',win]
        PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
        time.sleep(3); PF.open_doc_api(pcb,win)
        print(board,'ready',PF.ready(base,pcb,proj,win),flush=True)
        v=ex("var s=await eda.pcb_Layer.getStackup(); var ls=(s.layers||[]).filter(function(x){return x.layerId>=15;}); return JSON.stringify(ls);")
        print(' stackup>=15:',v,flush=True)
        v=ex("var ids=await eda.pcb_PrimitivePour.getAllPrimitiveId(); var out=[]; for(var i=0;i<ids.length;i++){var p=await eda.pcb_PrimitivePour.get(ids[i]); if(!p) continue; var o={id:ids[i]}; try{o.net=p.getState_Net();}catch(e){o.net='ERR';} try{o.layer=p.getState_Layer();}catch(e){} try{o.name=p.getState_PourName?p.getState_PourName():'n/a';}catch(e){o.name='ERR';} out.push(o);} return JSON.stringify(out);")
        print(' pour objects:',v,flush=True)
print('DONE')
