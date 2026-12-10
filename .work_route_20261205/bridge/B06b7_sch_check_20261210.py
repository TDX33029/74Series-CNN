#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b7原理图核查: 板信息/页数/逐页器件清点 + 与Protel导出及权威模型对比。只读, 持edalock。"""
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B06A_CONV2_b7'
res={'board':board}
with eda_lock(timeout=3600, tag='B06b7-sch-check'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,'proj',proj[:8],'pcb',pcb,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    print('openProject:',ex('return String(await eda.dmt_Project.openProject("%s"));'%proj),flush=True)
    time.sleep(4)
    boards=json.loads(ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {name:x.name,sch:x.schematic&&x.schematic.uuid,pcb:x.pcb&&x.pcb.uuid,pages:(x.schematic&&x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));'))
    hit=[b for b in boards if b.get('pcb')==pcb]
    print('board hit:',hit,flush=True)
    res['board_info']=hit
    if not hit: sys.exit(1)
    bi=hit[0]
    alldes=[]
    for pg in bi['pages']:
        ex('await eda.dmt_EditorControl.openDocument("%s"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";'%pg['u'])
        des=json.loads(ex('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var out=[]; for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(o){var d=o.getState_Designator(); if(d) out.push(d);}} return JSON.stringify(out);'))
        cnt=collections.Counter(des)
        print('PAGE',pg['n'],pg['u'],'primitives with des=',len(des),'unique=',len(cnt),flush=True)
        print(' sample:',sorted(cnt)[:40],flush=True)
        res.setdefault('pages',{})[pg['n']]={'uuid':pg['u'],'count':len(des),'unique':len(cnt),'designators':sorted(cnt)}
        alldes+=des
        ex('try{await eda.dmt_EditorControl.closeDocument("%s");}catch(e){} return "closed";'%pg['u'])
    res['all_unique']=sorted(set(alldes))
    json.dump(res,open('.work_route_20261205/bridge/B06b7_sch_check_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
# compare files
schdes=set(res.get('all_unique') or [])
dump=json.load(open(ROOT+r'/.work_route_20261205/dumps_now/B06A_CONV2_b7.json',encoding='utf-8'))
pcbdes={c.get('designator') for c in dump['components']}
print('sch unique',len(schdes),'pcb unique',len(pcbdes))
print('sch-only:',sorted(schdes-pcbdes))
print('pcb-only:',sorted(pcbdes-schdes))
