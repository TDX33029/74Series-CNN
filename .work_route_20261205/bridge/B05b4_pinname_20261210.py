#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-pinname'):
    proj,pcb=PF.resolve('B05A_POOL1_b4'); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    ex('await eda.dmt_EditorControl.openDocument("6b499198b3846a0f"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";')
    code=('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var out={};'
          'for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(!o) continue; var d=o.getState_Designator();'
          ' if(d!=="J1"&&d!=="J2") continue; var pins=await o.getAllPins(); var arr=[];'
          ' for(var k=0;k<pins.length;k++){var pn=pins[k]; arr.push({name:pn.getState_PinName&&pn.getState_PinName(),num:pn.getState_PinNumber&&pn.getState_PinNumber(),x:pn.getState_X&&pn.getState_X(),y:pn.getState_Y&&pn.getState_Y()});}'
          ' out[d]={lib:o.getState_LibraryName&&o.getState_LibraryName(),comp:o.getState_Component&&o.getState_Component(),pins:arr}; }'
          'return JSON.stringify(out);')
    v=ex(code)
    try:
        d=json.loads(v)
        for des in ('J1','J2'):
            info=d.get(des) or {}
            print(des,'comp:',info.get('comp'),'lib:',info.get('lib'),'pins:',len(info.get('pins') or []),flush=True)
            for a in (info.get('pins') or [])[:14]: print('  ',a,flush=True)
            json.dump(d,open('.work_route_20261205/bridge/B05b4_jpins_full.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    except Exception as e:
        print('parse err',e,str(v)[:1500],flush=True)
print('DONE')
