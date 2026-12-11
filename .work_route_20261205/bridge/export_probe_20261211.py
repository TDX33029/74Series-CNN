#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='export-probe'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value'), so
    print('open B05R:',ex('return String(await eda.dmt_Project.openProject("2a6c04d9a5634c1a9af943051daac1b3"));')[0],flush=True)
    time.sleep(4)
    v,_=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.filter(function(x){return x.pcb&&x.pcb.uuid==="65990a1f5e3909e3";}).map(function(x){return {n:x.name,pcb:x.pcb.uuid,pages:(x.schematic.page||[]).map(function(p){return p.name+"|"+p.uuid;})};}));')
    print('B05b1 board:',v,flush=True)
    try: page=json.loads(v)[0]['pages'][0].split('|')[1]
    except Exception: page=None
    print('page',page,flush=True)
    code=('var tabId=await eda.dmt_EditorControl.openDocument("%s");'
          'await new Promise(function(r){setTimeout(r,1200);});'
          'var doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();'
          'if(!doc||doc.documentType!==1) return JSON.stringify({err:"not sch "+(doc&&doc.documentType)});'
          'var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2");'
          'var t=await f.text(); window.__nltab=tabId; return t;')%page
    text,raw=ex(code)
    print('type',type(text),'len',len(text) if isinstance(text,str) else text,flush=True)
    if isinstance(text,str):
        print('HEAD:',repr(text[:300]),flush=True)
        print('nets count:',text.count('\n(\n'),flush=True)
    else:
        print('RAW:',(raw or '')[-1200:],flush=True)
print('DONE')
