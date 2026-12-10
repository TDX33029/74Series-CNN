#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-jpos'):
    proj,pcb=PF.resolve('B05A_POOL1_b4'); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    ex('await eda.dmt_EditorControl.openDocument("6b499198b3846a0f"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";')
    code=('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var out={};'
          'for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(!o) continue; var d=o.getState_Designator();'
          ' if(d!=="J1"&&d!=="J2"&&d!=="U5010") continue;'
          ' var pins=await o.getAllPins(); var arr=[];'
          ' for(var k=0;k<Math.min(3,pins.length);k++){var pn=pins[k]; arr.push({x:pn.getState_X&&pn.getState_X(),y:pn.getState_Y&&pn.getState_Y(),name:pn.getState_PinName&&pn.getState_PinName()});}'
          ' out[d]={x:o.getState_X&&o.getState_X(),y:o.getState_Y&&o.getState_Y(),rot:o.getState_Rotation&&o.getState_Rotation(),npins:pins.length,sample:arr}; }'
          'return JSON.stringify(out);')
    print(ex(code),flush=True)
    # wires touching J area: find wires with an endpoint within J1 bbox-ish (use J1 anchor +/-)
    code2=('var wids=await eda.sch_PrimitiveWire.getAllPrimitiveId(); var hits=[];'
           'for(var i=0;i<wids.length;i++){var w=await eda.sch_PrimitiveWire.get(wids[i]); if(!w) continue; var pts=w.getState_Points?w.getState_Points():[];'
           ' hits.push({pid:wids[i],net:w.getState_Net?w.getState_Net():"?",pts:pts});}'
           'return JSON.stringify({n:hits.length,sample:hits.slice(0,2)});')
    v=ex(code2)
    print('wires sample:',str(v)[:1200],flush=True)
print('DONE')
