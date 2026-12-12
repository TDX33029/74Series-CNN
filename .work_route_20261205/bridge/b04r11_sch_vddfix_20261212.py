#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-11原理图修复(用户授权): 23颗芯片VDD脚的GND网络标志换为+5V标志。
每脚: 在其短导线远端新建+5V Power标志 -> 删除原GND标志 -> 存盘; 全程导出网表前后逐脚diff断言仅23脚变化。
用法: python b04r11_sch_vddfix_20261212.py"""
import json, os, sys, time, re
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
PROJ='f915e75a7ef6476a9362d994bfcd2727'; PCB='59cd0b445c5584b0'; PAGE='c22915c7b7936e03'
VDD={'U79':'14','U125':'16','U126':'16','U127':'16','U128':'16','U129':'20','U142':'16','U143':'16','U144':'20','U145':'16','U146':'16','U147':'16','U148':'16','U152':'16','U153':'16','U154':'16','U155':'16','U156':'16','U157':'16','U158':'16','U159':'16','U160':'20','U161':'20'}
def parse_protel2_text(t):
    lines=t.replace('\r\n','\n').splitlines()
    pinnet={}; i=0
    while i<len(lines):
        if lines[i].strip()=='(':
            net=lines[i+1].strip() if i+1<len(lines) else ''; j=i+2
            while j<len(lines) and lines[j].strip()!=')':
                tk=lines[j].strip().split()
                if tk: pinnet[tk[0]]=net
                j+=1
            i=j+1
        else: i+=1
    return pinnet
with eda_lock(timeout=7200, tag='b04r11-sch-vddfix'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    def ex(code,timeout=900):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],timeout+300)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    print('openProject:',ex('return String(await eda.dmt_Project.openProject("%s"));'%PROJ),flush=True)
    time.sleep(4)
    print('openDocument:',ex('var t=await eda.dmt_EditorControl.openDocument("%s"); window.__tab=t; await new Promise(function(r){setTimeout(r,1500);}); return String(t);'%PAGE),flush=True)
    def save(): return ex('try{await eda.dmt_EditorControl.saveDocument();}catch(e){} return "saved";',300)
    def export_text():
        return ex('var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2"); var t=await f.text(); return t;',900)
    before_txt=export_text()
    assert isinstance(before_txt,str) and before_txt.startswith('PROTEL NETLIST 2.0'),str(before_txt)[:200]
    open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\B04R11_sch_before_vddfix.enet','w',encoding='utf-8',newline='').write(before_txt.replace('\r\n','\n'))
    before=parse_protel2_text(before_txt)
    for d,pn in VDD.items():
        assert before.get(f'{d}-{pn}')=='GND',(d,pn,before.get(f'{d}-{pn}'))
    print('before export OK: 23 VDD pins all GND in sch',flush=True)
    # locate per-pin stub far-end + flag id (read-only scan in JS)
    code='''
    const VDD=%s;
    const pcs=await eda.sch_PrimitiveComponent.getAllPrimitiveId();
    const byDes={}; const flags={};
    const rk=function(v){return Math.round(v*100)/100;};
    for(const id of (pcs||[])){
      const c=await eda.sch_PrimitiveComponent.get(id); if(!c) continue;
      let t='',d=''; try{t=c.getState_ComponentType();}catch(e){}
      try{d=String(c.getState_Designator()||'');}catch(e){}
      if(t==='part'){ if(VDD[d]) byDes[d]=c; }
      else if(t==='netflag'){
        let x=null,y=null; try{x=c.getState_X();}catch(e){} try{y=c.getState_Y();}catch(e){}
        if(x===null||y===null) continue;
        const k=rk(x)+','+rk(y); (flags[k]=flags[k]||[]).push(id);
      }
    }
    const wires=await eda.sch_PrimitiveWire.getAll();
    const at={};
    for(const w of (wires||[])){
      const L=w.getState_Line?w.getState_Line():null; if(!L||L.length<4) continue;
      const wid=w.getState_PrimitiveId();
      for(const e of [[L[0],L[1]],[L[2],L[3]]]){ const k=rk(e[0])+','+rk(e[1]); (at[k]=at[k]||[]).push({id:wid,line:L}); }
    }
    const out={};
    for(const d in VDD){
      const c=byDes[d]; if(!c){out[d]={err:'comp nf'}; continue;}
      const pins=await c.getAllPins();
      let pin=null; for(const p of (pins||[])){ if(String(p.getState_PinNumber())===VDD[d]) pin=p; }
      if(!pin){out[d]={err:'pin nf'}; continue;}
      const x=pin.getState_X(), y=pin.getState_Y();
      const ws=at[rk(x)+','+rk(y)]||[];
      if(!ws.length){out[d]={err:'no wire',x:x,y:y}; continue;}
      const L=ws[0].line;
      let fx,fy;
      if(rk(L[0])===rk(x)&&rk(L[1])===rk(y)){fx=L[2];fy=L[3];}else{fx=L[0];fy=L[1];}
      const fl=flags[rk(fx)+','+rk(fy)]||[];
      out[d]={x:x,y:y,fx:fx,fy:fy,flagIds:fl};
    }
    return JSON.stringify(out);
    '''%json.dumps(VDD)
    v=ex(code,1200)
    plan=json.loads(v)
    print('plan:',json.dumps(plan,ensure_ascii=False)[:1500],flush=True)
    for d in VDD:
        assert 'err' not in plan[d],(d,plan[d])
        assert len(plan[d]['flagIds'])==1,(d,plan[d])
    # apply per pin: create +5V flag at far end, delete old flag, save
    for d,pn in sorted(VDD.items()):
        fx,fy=plan[d]['fx'],plan[d]['fy']; old=plan[d]['flagIds'][0]
        r=ex("try{await eda.sch_PrimitiveComponent.createNetFlag('Power','+5V',%s,%s); return 'ok';}catch(e){return 'err:'+String(e);}"%(json.dumps(fx),json.dumps(fy)),300)
        print(d,'pin'+pn,'create +5V flag at',(fx,fy),':',r,flush=True)
        assert r=='ok',(d,r)
        r=ex("await eda.sch_PrimitiveComponent.delete('%s'); return 'ok';"%old,300)
        print(d,'delete old GND flag',old,':',r,flush=True)
        assert r=='ok',(d,r)
        print(d,'save:',save(),flush=True)
    after_txt=export_text()
    assert isinstance(after_txt,str) and after_txt.startswith('PROTEL NETLIST 2.0')
    open(r'C:\Users\Lenovo\AppData\Local\Temp\opencode\B04R11_sch_after_vddfix.enet','w',encoding='utf-8',newline='').write(after_txt.replace('\r\n','\n'))
    after=parse_protel2_text(after_txt)
    diffs=[]
    keys=set(before)|set(after)
    for k in sorted(keys):
        if before.get(k)!=after.get(k): diffs.append((k,before.get(k),after.get(k)))
    print('export diffs:',len(diffs),flush=True)
    for x in diffs: print('  DIFF',x,flush=True)
    expect={f'{d}-{pn}' for d,pn in VDD.items()}
    assert {x[0] for x in diffs}==expect, diffs
    assert all(x[1]=='GND' and x[2]=='+5V' for x in diffs), diffs
    print('SCH VDD FIX VERIFIED: exactly 23 pins GND->+5V, nothing else changed',flush=True)
    try: ex('try{await eda.dmt_EditorControl.closeDocument(window.__tab);}catch(e){} return "closed";',300)
    except Exception: pass
print('DONE')
