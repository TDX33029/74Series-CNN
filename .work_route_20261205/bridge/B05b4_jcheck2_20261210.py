#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-jcheck2'):
    proj,pcb=PF.resolve('B05A_POOL1_b4'); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    ex('await eda.dmt_EditorControl.openDocument("6b499198b3846a0f"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";')
    code=('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var out={};'
          'var pins=await eda.sch_PrimitivePin.getAllPrimitiveId();'
          'var pinByComp={};'
          'for(var i=0;i<pins.length;i++){var p=await eda.sch_PrimitivePin.get(pins[i]); if(p){var cp=p.getState_ComponentPrimitiveId&&p.getState_ComponentPrimitiveId(); (pinByComp[cp]=pinByComp[cp]||[]).push(pins[i]);}}'
          'for(var j=0;j<ids.length;j++){var o=await eda.sch_PrimitiveComponent.get(ids[j]); if(!o) continue; var d=o.getState_Designator();'
          ' if(d==="J1"||d==="J2"||d==="U5010"||d==="J3"||d==="J4"){ out[d]={npins:(pinByComp[ids[j]]||[]).length}; }}'
          'var wires=await eda.sch_PrimitiveWire.getAllPrimitiveId(); out.__wires=wires.length;'
          'return JSON.stringify(out);')
    print(ex(code),flush=True)
    # netlist via sch API alternative: getNetlistFile with different type?
    print('ManufactureData methods:',ex('return Object.getOwnPropertyNames(eda.sch_ManufactureData).join(",");'),flush=True)
    print('proto:',ex('return Object.getOwnPropertyNames(Object.getPrototypeOf(eda.sch_ManufactureData)).join(",");'),flush=True)
print('DONE')
