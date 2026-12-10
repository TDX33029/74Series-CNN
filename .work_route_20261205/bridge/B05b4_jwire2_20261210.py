#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-jwire2'):
    proj,pcb=PF.resolve('B05A_POOL1_b4'); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    ex('await eda.dmt_EditorControl.openDocument("6b499198b3846a0f"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";')
    # wire object methods + one sample dump
    code=('var wids=await eda.sch_PrimitiveWire.getAllPrimitiveId();'
          'var w=await eda.sch_PrimitiveWire.get(wids[0]);'
          'var ms=Object.getOwnPropertyNames(Object.getPrototypeOf(w));'
          'var info={methods:ms};'
          'for(var m of ms){ if(m.indexOf("getState")===0){ try{ info[m]=JSON.stringify(w[m]()).slice(0,200); }catch(e){ info[m]="ERR "+String(e).slice(0,80); } } }'
          'return JSON.stringify(info);')
    print(ex(code),flush=True)
print('DONE')
