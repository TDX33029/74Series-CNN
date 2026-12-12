#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读诊断: 对比B06b3/B09b5层叠(getStackup + getAllLayers + copperLayers数)。用法: EDA_WINDOW=<id> python stackup_diag_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='stackup-diag'):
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
        print(' copperLayers:',ex("return String(await eda.pcb_Layer.getTheNumberOfCopperLayers());"),flush=True)
        v=ex("var s=await eda.pcb_Layer.getStackup(); return JSON.stringify(s);")
        print(' stackup:',str(v)[:1500],flush=True)
        v=ex("var ls=await eda.pcb_Layer.getAllLayers(); return JSON.stringify(ls.filter(function(x){return x.id>=1&&x.id<=18;}).map(function(x){return {id:x.id,t:x.type,n:x.name};}));")
        print(' layers1-18:',v,flush=True)
print('DONE')
