#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B05b4-pages'):
    proj,pcb=PF.resolve('B05A_POOL1_b4'); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(4)
    v=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {name:x.name,sch:x.schematic&&x.schematic.uuid,pcb:x.pcb&&x.pcb.uuid,pages:(x.schematic&&x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));')
    boards=json.loads(v)
    print('boards in B05R_POOL1:',len(boards))
    for b in boards: print(' ',b['name'],'sch',str(b.get('sch'))[:8],'pages',[(p['n'],p['u'][:8]) for p in b.get('pages') or []])
    hit=[b for b in boards if b.get('pcb')==pcb][0]
    for pg in hit['pages']:
        ex('await eda.dmt_EditorControl.openDocument("%s"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";'%pg['u'])
        des=json.loads(ex('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var out=[]; for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(o){var d=o.getState_Designator(); if(d) out.push(d);}} return JSON.stringify(out);'))
        print('PAGE',pg['n'],'count',len(des),'J present:',[d for d in des if d in ('J1','J2','J3','J4')],flush=True)
        ex('try{await eda.dmt_EditorControl.closeDocument("%s");}catch(e){} return "closed";'%pg['u'])
print('DONE')
