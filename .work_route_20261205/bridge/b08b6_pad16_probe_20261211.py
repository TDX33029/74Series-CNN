#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读探针: EDA引擎中U16016_16与U16016_8焊盘状态对比。用法: EDA_WINDOW=<id> python b08b6_pad16_probe_20261211.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='b08b6-pad16-probe'):
    proj,pcb=PF.resolve('B08A_FC1_b6'); win=PF.window(); print('win',win,flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
    time.sleep(3); PF.open_doc_api(pcb,win)
    print('ready',PF.ready(base,pcb,proj,win),flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    code=("var ids=await eda.pcb_PrimitivePad.getAllPrimitiveId(); var out=[];"
          "for(var i=0;i<ids.length;i++){var p=await eda.pcb_PrimitivePad.get(ids[i]); if(!p) continue;"
          " var x=p.getState_X(),y=p.getState_Y();"
          " if(Math.abs(x-1067)<2&&Math.abs(y-2023.1)<2||Math.abs(x-1767)<2&&Math.abs(y-1733.4)<2){"
          " var o={id:ids[i],x:x,y:y};"
          " try{o.net=p.getState_Net();}catch(e){o.net='ERR'+e;}"
          " try{o.pin=p.getState_PadNumber();}catch(e){}"
          " try{o.layer=p.getState_Layer();}catch(e){}"
          " try{o.type=p.getState_PadType();}catch(e){}"
          " try{o.designator=p.getState_Designator?p.getState_Designator():'n/a';}catch(e){o.designator='ERR';}"
          " out.push(o);}}"
          " return JSON.stringify(out);")
    v=ex(code)
    print('probe result:',v,flush=True)
print('DONE')
