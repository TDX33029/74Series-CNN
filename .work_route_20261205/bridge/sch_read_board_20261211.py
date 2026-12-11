#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读: 某B06板原理图页器件坐标清单。用法: EDA_WINDOW=<id> python sch_read_board_20261211.py <board> <pcbUuid>"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board=sys.argv[1]; PCB=sys.argv[2]; PROJ='e454e80a3103434389e53635d4a89db0'
with eda_lock(timeout=1800, tag='sch-read-board'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    def ex(code,timeout=600):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],timeout+300)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    print('open B06:',ex('return String(await eda.dmt_Project.openProject("%s"));'%PROJ),flush=True)
    time.sleep(4)
    v=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.filter(function(x){return x.pcb&&x.pcb.uuid==="%s";}).map(function(x){return {n:x.name,sch:x.schematic.uuid,pages:(x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));'%PCB)
    print('board:',v,flush=True)
    info=json.loads(v)[0]; page=info['pages'][0]['u']
    code=('var tabId=await eda.dmt_EditorControl.openDocument("%s");'
          'await new Promise(function(r){setTimeout(r,1000);});'
          'var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId();'
          'var out=[];'
          'for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(!o) continue;'
          ' var t=""; try{t=o.getState_ComponentType();}catch(e){}'
          ' if(t!=="part") continue;'
          ' var d="",x=null,y=null;'
          ' try{d=o.getState_Designator();}catch(e){}'
          ' try{x=o.getState_X();}catch(e){}'
          ' try{y=o.getState_Y();}catch(e){}'
          ' out.push({d:d,x:x,y:y,id:ids[i]});}'
          'window.__tab=tabId; return JSON.stringify(out);')%page
    v=ex(code,900)
    comps=json.loads(v) if v else []
    ex('try{await eda.dmt_EditorControl.closeDocument(window.__tab);}catch(e){} return "closed";')
    print('parts:',len(comps),'page:',page,'sch:',info.get('sch'),flush=True)
    for c in sorted(comps,key=lambda z:str(z.get('d'))):
        if str(c.get('d')).startswith('U') or str(c.get('d')).startswith('J'):
            print(' ',c.get('d'),c.get('x'),c.get('y'),flush=True)
    json.dump({'board':board,'sch':info.get('sch'),'page':page,'comps':comps},open(ROOT+f'/.work_route_20261205/bridge/{board}_sch_before.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
