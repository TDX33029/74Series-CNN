#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-jmap'):
    proj,pcb=PF.resolve('B05A_POOL1_b4'); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    ex('await eda.dmt_EditorControl.openDocument("6b499198b3846a0f"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";')
    code=('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var pinpts={};'
          'for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(!o) continue; var d=o.getState_Designator();'
          ' if(d!=="J1"&&d!=="J2") continue; var pins=await o.getAllPins(); var arr=[];'
          ' for(var k=0;k<pins.length;k++){arr.push([pins[k].getState_X&&pins[k].getState_X(),pins[k].getState_Y&&pins[k].getState_Y(),pins[k].getState_PinNumber&&pins[k].getState_PinNumber()]);}'
          ' pinpts[d]=arr; }'
          'var wids=await eda.sch_PrimitiveWire.getAllPrimitiveId(); var out={J1:{},J2:{}};'
          'function near(arr,x,y){for(var k=0;k<arr.length;k++){ if(Math.abs(arr[k][0]-x)<1&&Math.abs(arr[k][1]-y)<1) return arr[k][2]; } return null;}'
          'for(var j=0;j<wids.length;j++){var w=await eda.sch_PrimitiveWire.get(wids[j]); if(!w) continue; var line=w.getState_Line(); var net=w.getState_Net();'
          ' if(!line) continue; for(var des of ["J1","J2"]){ for(var q=0;q<line.length;q+=2){ var nm=near(pinpts[des],line[q],line[q+1]); if(nm!==null){ out[des][nm]=net; break; } } } }'
          'return JSON.stringify(out);')
    v=ex(code)
    print(v[:4000],flush=True)
    try:
        d=json.loads(v)
        json.dump(d,open('.work_route_20261205/bridge/B05b4_sch_jnets.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
        # compare with PCB pads
        snap=json.load(open('.work_route_20261205/bridge/B05b4_snap_check.json',encoding='utf-8'))
        for des in ('J1','J2'):
            pcbmap={}
            for c in snap['components']:
                if c.get('designator')==des:
                    for p in c.get('pads') or []: pcbmap[str(p.get('padNumber'))]=(p.get('net') or '')
            diffs=[]
            for pin,net in sorted((d.get(des) or {}).items(),key=lambda kv:int(kv[0])):
                if pcbmap.get(pin,'')!=net: diffs.append((pin,net,pcbmap.get(pin)))
            print(des,'sch-connected pins:',len(d.get(des) or {}),'mismatches:',diffs,flush=True)
    except Exception as e: print('err',e,flush=True)
print('DONE')
