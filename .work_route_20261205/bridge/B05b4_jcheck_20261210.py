#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-jcheck'):
    proj,pcb=PF.resolve('B05A_POOL1_b4'); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    ex('await eda.dmt_EditorControl.openDocument("6b499198b3846a0f"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";')
    # find J1/J2 primitives and dump their state
    code=('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var out=[];'
          'for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(!o) continue; var d=o.getState_Designator();'
          ' if(d==="J1"||d==="J2"||d==="U5010"){ var io={des:d,pid:ids[i]};'
          ' try{io.name=o.getState_Name&&o.getState_Name();}catch(e){}'
          ' try{io.other=o.getState_OtherProperty&&o.getState_OtherProperty();}catch(e){io.other=String(e);}'
          ' try{io.lib=o.getState_LibraryName&&o.getState_LibraryName();}catch(e){}'
          ' try{io.comp=o.getState_Component&&o.getState_Component();}catch(e){}'
          ' out.push(JSON.stringify(io)); }}'
          'return JSON.stringify(out);')
    v=ex(code)
    try:
        arr=json.loads(v)
        for s in arr: print(s[:2000],flush=True)
    except Exception: print('raw:',str(v)[:2000],flush=True)
    # also: what does getNetlistFile include? check a known U5010 present in text
    t=open('.work_route_20261205/bridge/B05b4_fresh.enet',encoding='utf-8',errors='replace').read()
    print('U5010 in export:',t.count('DESIGNATOR\nU5010'), 'J3/J4 in export:',t.count('DESIGNATOR\nJ3'),t.count('DESIGNATOR\nJ4'),flush=True)
print('DONE')
