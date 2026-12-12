#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读探查B04R-11原理图: 23个VDD脚的引脚坐标/连接导线/远端网络标志。用法: python b04r11_sch_probe_20261212.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
PROJ='f915e75a7ef6476a9362d994bfcd2727'; PCB='59cd0b445c5584b0'
VDD={'U79':'14','U125':'16','U126':'16','U127':'16','U128':'16','U129':'20','U142':'16','U143':'16','U144':'20','U145':'16','U146':'16','U147':'16','U148':'16','U152':'16','U153':'16','U154':'16','U155':'16','U156':'16','U157':'16','U158':'16','U159':'16','U160':'20','U161':'20'}
GNDP={'U79':'7','U125':'8','U129':'10','U144':'10'}
with eda_lock(timeout=1800, tag='b04r11-sch-probe'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    def ex(code,timeout=900):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],timeout+300)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    print('openProject:',ex('return String(await eda.dmt_Project.openProject("%s"));'%PROJ),flush=True)
    time.sleep(4)
    v=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.filter(function(x){return x.pcb&&x.pcb.uuid==="%s";}).map(function(x){return {n:x.name,pages:(x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));'%PCB)
    print('board:',v,flush=True)
    info=json.loads(v)[0]; page=info['pages'][0]['u']
    print('page:',info['pages'],flush=True)
    want=json.dumps({d:VDD[d] for d in VDD})
    wantg=json.dumps({d:GNDP[d] for d in GNDP})
    code='''
    var tabId=await eda.dmt_EditorControl.openDocument("%s");
    await new Promise(function(r){setTimeout(r,1500);});
    window.__tab=tabId;
    const want=%s, wantg=%s;
    const pcs = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
    const wires = await eda.sch_PrimitiveWire.getAll();
    const at={};
    for(const w of (wires||[])){
      const L=w.getState_Line?w.getState_Line():null; if(!L||L.length<4) continue;
      const id=w.getState_PrimitiveId(), net=w.getState_Net()||'';
      for(const e of [[L[0],L[1]],[L[2],L[3]]]){ const k=e[0]+','+e[1]; if(!at[k]) at[k]={id:id,net:net,line:L}; }
    }
    const others=[];
    const pininfo={};
    for(const id of (pcs||[])){
      const c=await eda.sch_PrimitiveComponent.get(id); if(!c) continue;
      let t=''; try{t=c.getState_ComponentType();}catch(e){}
      let d=''; try{d=String(c.getState_Designator()||'');}catch(e){}
      if(t!=='part'){
        let x=null,y=null; try{x=c.getState_X();}catch(e){} try{y=c.getState_Y();}catch(e){}
        others.push({id:id,type:t,des:d,x:x,y:y});
        continue;
      }
      if(!want[d] && !wantg[d]) continue;
      const pins=await c.getAllPins();
      pininfo[d]=[];
      for(const p of (pins||[])){
        const n=String(p.getState_PinNumber()), x=p.getState_X(), y=p.getState_Y();
        const w=at[x+','+y]||null;
        pininfo[d].push({n:n,x:x,y:y,wire:w?w.id:null,net:w?w.net:null,line:w?w.line:null});
      }
    }
    return JSON.stringify({pininfo:pininfo, others:others});
    '''%(page,want,wantg)
    v=ex(code,1200)
    data=json.loads(v) if v else {}
    json.dump(data,open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\b04r11_sch_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    pi=data.get('pininfo') or {}
    for d in sorted(VDD):
        pins={p['n']:p for p in pi.get(d) or []}
        pv=pins.get(VDD[d],{})
        extra=''
        if d in GNDP:
            pg=pins.get(GNDP[d],{}); extra=f" GNDpin{GNDP[d]} net={pg.get('net')} wire={pg.get('wire')}"
        print(f"{d} VDDpin{pv.get('n')} at ({pv.get('x')},{pv.get('y')}) net={pv.get('net')!r} wire={pv.get('wire')} line={pv.get('line')}{extra}",flush=True)
    others=data.get('others') or []
    print('non-part components (netflags etc):',len(others),flush=True)
    for o in others[:40]: print('  ',o,flush=True)
    ex('try{await eda.dmt_EditorControl.closeDocument(window.__tab);}catch(e){} return "closed";')
print('DONE')
