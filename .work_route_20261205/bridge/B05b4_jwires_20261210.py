#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-jwires'):
    proj,pcb=PF.resolve('B05A_POOL1_b4'); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    ex('await eda.dmt_EditorControl.openDocument("6b499198b3846a0f"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";')
    # wires connected to J1/J2 pins? get all pins of page via sch_PrimitivePin? try component pin enumeration alternative:
    # Use sch_PrimitiveComponent pin objects via getAllPins? Probe methods of a component object.
    code=('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var res={};'
          'for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(!o) continue; var d=o.getState_Designator();'
          ' if(d!=="J1"&&d!=="J2") continue;'
          ' var info={methods:Object.getOwnPropertyNames(Object.getPrototypeOf(o)).filter(function(x){return x.indexOf("Pin")>=0||x.indexOf("pin")>=0;})};'
          ' res[d]=info; } return JSON.stringify(res);')
    print('methods:',ex(code),flush=True)
    # wires: count by net prefix for J-related nets (POOL1_OUT etc.) and list nets touching J pins via getState_Net on wires near J coords is complex; instead dump all wire nets containing POOL1_OUT
    code2=('var wids=await eda.sch_PrimitiveWire.getAllPrimitiveId(); var cnt={}; var tot=0;'
           'for(var i=0;i<wids.length;i++){var w=await eda.sch_PrimitiveWire.get(wids[i]); if(!w) continue; tot++; var n=w.getState_Net?w.getState_Net():"?"; cnt[n]=(cnt[n]||0)+1;}'
           'return JSON.stringify({tot:tot,nets:Object.keys(cnt).length});')
    print('wires:',ex(code2),flush=True)
    # try export with Altium/Pads type? check getNetlistFile arg variants quickly for J presence
    for typ in ('Protel2','Pads','Altium'):
        v=json.loads(ex('var f=await eda.sch_ManufactureData.getNetlistFile("nl","%s"); var t=await f.text(); return JSON.stringify({len:t.length,j1:t.indexOf("J1-")>=0||t.indexOf("J1\\\\n")>=0,desJ:(t.match(/DESIGNATOR\\nJ/g)||[]).length});'%typ))
        print('type',typ,v,flush=True)
print('DONE')
