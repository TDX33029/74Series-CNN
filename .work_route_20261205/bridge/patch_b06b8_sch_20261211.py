#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06 b8原理图补件(仅10颗逻辑IC): 探针建删1件验引脚 -> 批量放件 -> 逐脚标签/电源符号 -> 导网表逐脚验收。
用法: EDA_WINDOW=<id> python patch_b06b8_sch_20261211.py"""
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
PROJ='e454e80a3103434389e53635d4a89db0'; PCB='e7043881cedd9ec8'; PAGE='adee8ad578fa96d9'
LIB='0819f05c4eef4c71ace90d822a990e87'
UU={'SN74HC161N':'02c9efe8d84b453fa4b1e4c01bdc2076','SN74HC688N':'64c698fe56314291be3adc5195ea5ce4','CD74HC283E':'4cdc32bf09174d6a8952e3dd3ad3794e'}
ADD=json.load(open(ROOT+r'/Simulation5/reports/B06_ADD_LIST_20261211.json',encoding='utf-8'))['boards']['B06A_CONV2_b8']
SLOTS=[(1000,820),(1400,820),(1800,820),(200,1120),(600,1120),(1000,1120),(1400,1120),(1800,1120),(2200,520),(2200,820)]
assert len(ADD)==10 and len(SLOTS)==10
EXPECT={x['ref']:{str(p['pad']):(p.get('net') or '') for p in x['pins']} for x in ADD}
def ex_factory(win):
    def ex(code,timeout=600):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],timeout+300)
        v=(PF.jl(so) or {}).get('result',{}).get('value')
        return v,rc,so
    return ex
with eda_lock(timeout=7200, tag='b06b8-sch-patch'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    ex=ex_factory(win)
    print('open B06:',ex('return String(await eda.dmt_Project.openProject("%s"));'%PROJ)[0],flush=True)
    time.sleep(4)
    v,_,_=ex('var t=await eda.dmt_EditorControl.openDocument("%s"); await new Promise(function(r){setTimeout(r,1200);}); var d=await eda.dmt_SelectControl.getCurrentDocumentInfo(); window.__tab=t; return JSON.stringify({type:d&&d.documentType});'%PAGE)
    print('doc:',v,flush=True)
    assert v and '"type":1' in v.replace(' ',''), f'not sch doc {v}'
    def save():
        ex('try{await eda.dmt_EditorControl.saveDocument();}catch(e){} return "saved";',180)
    def partmap():
        v,_,_=ex('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var o={}; for(var i=0;i<ids.length;i++){var c=await eda.sch_PrimitiveComponent.get(ids[i]); if(!c) continue; var t=""; try{t=c.getState_ComponentType();}catch(e){} if(t!=="part") continue; var d=""; try{d=c.getState_Designator();}catch(e){} if(d) o[d]={id:ids[i],x:c.getState_X?c.getState_X():null,y:c.getState_Y?c.getState_Y():null};} return JSON.stringify(o);',900)
        return json.loads(v) if v else {}
    before=partmap()
    print('before parts',len(before),flush=True)
    assert len(before)==66, len(before)
    for x in ADD: assert x['ref'] not in before, x['ref']
    conn_before={k:before.get(k) for k in ('J1','J2','J3','J4')}
    print('connectors before:',conn_before,flush=True)
    # lib precheck
    lst=[{'lib':LIB,'uu':u} for u in sorted(set(UU.values()))]
    v,_,_=ex('var lst=%s,bad=[]; for(var i=0;i<lst.length;i++){try{var d=await eda.lib_Device.get(lst[i].uu); if(!d) bad.push([lst[i].uu,"null"]);}catch(e){bad.push([lst[i].uu,String(e)]);}} return JSON.stringify({bad:bad});'%json.dumps(lst),420)
    print('lib precheck:',v,flush=True)
    assert v and '"bad":[]' in v.replace(' ','') or (v and json.loads(v).get('bad')==[]), v
    def create_parts(items):
        code=("var items=%s,made=[],errs=[];"
              "for(var i=0;i<items.length;i++){var it=items[i];"
              " try{var c=await eda.sch_PrimitiveComponent.create({libraryUuid:it.lib,uuid:it.uu},it.x,it.y,\"\",0,false,true,true);"
              " if(!c){errs.push([it.ref,'null']);continue;}"
              " var a=c.toAsync(); a.setState_Designator(it.ref); await a.done();"
              " var got=c.getState_Designator&&c.getState_Designator();"
              " if(got!==it.ref){errs.push([it.ref,'des='+got]);}else{made.push([it.ref,c.getState_PrimitiveId()]);}"
              " }catch(e){errs.push([it.ref,String(e)]);}}"
              " return JSON.stringify({made:made,errs:errs});")%json.dumps(items)
        v,rc,so=ex(code,900)
        return json.loads(v) if v else {'made':[],'errs':[['all','no result rc=%s'%rc]]}
    def pins_of(pid):
        v,_,_=ex('var c=await eda.sch_PrimitiveComponent.get("%s"); if(!c) return JSON.stringify({err:"nf"}); var ps=await c.getAllPins(); if(!ps) return JSON.stringify({err:"np"}); return JSON.stringify({pins:ps.map(function(x){return {n:String(x.getState_PinNumber()),x:x.getState_X(),y:x.getState_Y()};})});'%pid,300)
        d=json.loads(v) if v else {}
        return d.get('pins') or []
    # --- probe: create+delete U8001 ---
    e0=ADD[0]; it0={'ref':e0['ref'],'lib':LIB,'uu':UU[e0['parttype']],'x':SLOTS[0][0],'y':SLOTS[0][1]}
    r=create_parts([it0]); print('probe create:',r,flush=True)
    assert r.get('made'), r
    pid0=r['made'][0][1]
    save()
    ps=pins_of(pid0)
    print('probe pins:',[(p['n'],round(p['x']),round(p['y'])) for p in ps],flush=True)
    exp_pins=set(EXPECT[e0['ref']].keys()); got_pins=set(p['n'] for p in ps)
    print('probe pin numbers match ADD_LIST:',exp_pins==got_pins,'missing',sorted(exp_pins-got_pins),'extra',sorted(got_pins-exp_pins),flush=True)
    assert exp_pins==got_pins
    v,_,_=ex("await eda.sch_PrimitiveComponent.delete('%s'); return 'ok';"%pid0,300)
    print('probe delete:',v,flush=True)
    save()
    after=partmap(); print('after probe-delete parts',len(after),flush=True)
    assert len(after)==66 and e0['ref'] not in after
    # --- commit: create all 10 ---
    items=[{'ref':x['ref'],'lib':LIB,'uu':UU[x['parttype']],'x':SLOTS[i][0],'y':SLOTS[i][1]} for i,x in enumerate(ADD)]
    r=create_parts(items); print('create all:',r,flush=True)
    assert len(r.get('made') or [])==10 and not r.get('errs'), r
    save()
    comp=partmap(); print('parts now',len(comp),flush=True)
    assert len(comp)==76
    for k in ('J1','J2','J3','J4'):
        assert comp.get(k)==conn_before.get(k), (k,comp.get(k),conn_before.get(k))
    print('connectors unchanged OK',flush=True)
    # --- labels/flags per pin, one exec per pin with retry ---
    def stick(x,y,nm):
        if nm=='GND':
            code="try{await eda.sch_PrimitiveComponent.createNetFlag('Ground','GND',%d,%d); return 'ok';}catch(e){return 'err:'+String(e);}"%(int(round(x)),int(round(y)))
        elif nm=='+5V':
            code="try{await eda.sch_PrimitiveComponent.createNetFlag('Power','+5V',%d,%d); return 'ok';}catch(e){return 'err:'+String(e);}"%(int(round(x)),int(round(y)))
        elif nm=='+VLED':
            code="try{await eda.sch_PrimitiveComponent.createNetFlag('Power','+VLED',%d,%d); return 'ok';}catch(e){return 'err:'+String(e);}"%(int(round(x)),int(round(y)))
        else:
            code="try{await eda.sch_PrimitiveAttribute.createNetLabel(%d,%d,%s); return 'ok';}catch(e){return 'err:'+String(e);}"%(int(round(x)),int(round(y)),json.dumps(nm,ensure_ascii=False))
        last=None
        for att in range(5):
            v,rc,so=ex(code,180); last=v
            if v=='ok': return True
            save(); time.sleep(1.5*(att+1))
        print('  stick FAIL',nm,x,y,last,flush=True)
        return False
    fails=[]; total=0
    for x in ADD:
        ref=x['ref']; pid=comp[ref]['id']
        for p in pins_of(pid):
            nm=EXPECT[ref].get(p['n'],'')
            if not nm or 'UNCONNECTED' in nm: continue
            total+=1
            if not stick(p['x'],p['y'],nm): fails.append((ref,p['n'],nm))
        print(' labels for',ref,'done (total so far',total,') fails',len(fails),flush=True)
        save()
    print('labels total',total,'fails',fails,flush=True)
    assert not fails
    # --- export verify ---
    v,_,_=ex('var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2"); var t=await f.text(); return t;',900)
    assert isinstance(v,str) and v.startswith('PROTEL NETLIST 2.0'), str(v)[:200]
    open(ROOT+'/.work_route_20261205/bridge/B06b8_after_sch_patch.enet','w',encoding='utf-8',newline='').write(v.replace('\r\n','\n'))
    # parse check targets
    import re
    comps=set(re.findall(r'DESIGNATOR\n(\S+)',v))
    print('export comps',len(comps),flush=True)
    for ref in EXPECT: assert ref in comps, ref
    for k in ('J1','J2','J3','J4'): assert k in comps, k
    # pin->net from export
    inv={}
    for m in re.finditer(r'\n\(\n([^\n]+)\n(.*?)\n\)',v.replace('\r\n','\n'),flags=re.S):
        nm=m.group(1).strip()
        for line in m.group(2).splitlines():
            tkn=line.strip().split()
            if len(tkn)>=1 and '-' in tkn[0]:
                des,pin=tkn[0].rsplit('-',1); inv[(des,pin)]=nm
    bad=[]
    for ref,mp in EXPECT.items():
        for pin,nm in mp.items():
            if 'UNCONNECTED' in nm or not nm: continue
            got=inv.get((ref,pin))
            if got!=nm: bad.append((ref,pin,nm,got))
    print('pin net mismatches:',len(bad),bad[:20],flush=True)
    assert not bad
    save()
    ex('try{await eda.dmt_EditorControl.closeDocument(window.__tab);}catch(e){} return "closed";',300)
    print('SCH PATCH DONE',flush=True)
