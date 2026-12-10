#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-jpins2'):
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
          ' var pins=await o.getAllPins();'
          ' var info={pinMethods:[],samples:[]};'
          ' if(pins.length){ info.pinMethods=Object.getOwnPropertyNames(Object.getPrototypeOf(pins[0]));'
          '  var pn=pins[0];'
          '  for(var m of info.pinMethods){ if(m.indexOf("getState")===0){ try{ info.samples.push(m+"="+JSON.stringify(pn[m]()).slice(0,120)); }catch(e){ info.samples.push(m+" ERR "+String(e).slice(0,80)); } } }'
          ' } out[d]=info; } return JSON.stringify(out);')
    v=ex(code)
    try:
        d=json.loads(v)
        for des,info in d.items():
            print(des,'methods:',info.get('pinMethods'),flush=True)
            for s in info.get('samples') or []: print('  ',s,flush=True)
    except Exception as e: print('err',e,str(v)[:1500],flush=True)
print('DONE')
