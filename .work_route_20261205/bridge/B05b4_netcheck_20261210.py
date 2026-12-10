#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B05b4原理图vsPCB核查: 官方API fresh导出Protel2 + 逐页器件清点 + 与PCB焊盘逐脚比。只读, 持edalock。"""
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B05A_POOL1_b4'
def parse_protel(text):
    m={}; comps={}
    # component blocks
    import re
    for part in text.split('\n[\n')[1:]:
        end=part.find('\n]')
        if end<0: continue
        blk=part[:end]
        dm=re.search(r'DESIGNATOR\n(\S+)',blk)
        if not dm: continue
        des=dm.group(1)
        fm=re.search(r'FOOTPRINT\n([^\n]+)',blk); pm=re.search(r'PARTTYPE\n([^\n]+)',blk)
        comps[des]={'fp':fm.group(1).strip() if fm else '?','pt':pm.group(1).strip() if pm else '?'}
    for part in text.split('\n(\n')[1:]:
        end=part.find('\n)')
        if end<0: continue
        lines=[l.strip() for l in part[:end].split('\n') if l.strip()]
        if not lines: continue
        net=lines[0]
        for ln in lines[1:]:
            tok=ln.split()
            if tok and '-' in tok[0]:
                d,p=tok[0].rsplit('-',1); m[(d,p)]=net
    return m,comps
res={'board':board}
with eda_lock(timeout=3600, tag='B05b4-netcheck'):
    proj,pcb=PF.resolve(board); win=PF.window(); print('win',win,'proj',proj[:8],'pcb',pcb,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    print('openProject:',ex('return String(await eda.dmt_Project.openProject("%s"));'%proj),flush=True)
    time.sleep(4)
    boards=json.loads(ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {name:x.name,sch:x.schematic&&x.schematic.uuid,pcb:x.pcb&&x.pcb.uuid,pages:(x.schematic&&x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));'))
    hit=[b for b in boards if b.get('pcb')==pcb]
    print('board:',hit,flush=True); res['board_info']=hit
    bi=hit[0]
    # per-page designators
    pages=[]
    for pg in bi['pages']:
        ex('await eda.dmt_EditorControl.openDocument("%s"); await new Promise(function(r){setTimeout(r,1000);}); return "opened";'%pg['u'])
        des=json.loads(ex('var ids=await eda.sch_PrimitiveComponent.getAllPrimitiveId(); var out=[]; for(var i=0;i<ids.length;i++){var o=await eda.sch_PrimitiveComponent.get(ids[i]); if(o){var d=o.getState_Designator(); if(d) out.push(d);}} return JSON.stringify(out);'))
        print('PAGE',pg['n'],'des count',len(des),'unique',len(set(des)),flush=True)
        pages.append({'name':pg['n'],'uuid':pg['u'],'designators':sorted(set(des))})
        ex('try{await eda.dmt_EditorControl.closeDocument("%s");}catch(e){} return "closed";'%pg['u'])
    res['pages']=pages
    # netlist export via first page, chunked
    page=bi['pages'][0]['u']
    v1=json.loads(ex('var tabId=await eda.dmt_EditorControl.openDocument("%s"); await new Promise(function(r){setTimeout(r,1200);}); var doc=await eda.dmt_SelectControl.getCurrentDocumentInfo(); if(!doc||doc.documentType!==1) return JSON.stringify({err:"not sch"}); var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2"); var t=await f.text(); window.__nltext=t; window.__nltab=tabId; return JSON.stringify({len:t.length});'%page))
    print('netlist len',v1,flush=True)
    text=''; i=0
    while i<v1['len']:
        chunk=ex('return window.__nltext.slice(%d,%d);'%(i,min(i+20000,v1['len'])))
        if chunk is None: break
        text+=chunk; i+=20000
    ex('try{await eda.dmt_EditorControl.closeDocument(window.__nltab);}catch(e){} return "closed";')
    open('.work_route_20261205/bridge/B05b4_fresh.enet','w',encoding='utf-8',newline='').write(text)
    sch,schcomps=parse_protel(text)
    print('sch pins',len(sch),'sch comps',len(schcomps),flush=True)
    # PCB fresh snapshot
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.ready(base,pcb,proj,win)
    snap=PF.snapshot(base)
    json.dump(snap,open('.work_route_20261205/bridge/B05b4_snap_check.json','w',encoding='utf-8'),ensure_ascii=False)
    pcbcomps={}
    pcbmap={}
    for c in snap['components']:
        des=c.get('designator'); pcbcomps[des]=c
        for p in c.get('pads') or []:
            pcbmap[(des,str(p.get('padNumber') or p.get('pin') or ''))]=(p.get('net') or '')
    print('pcb comps',len(pcbcomps),'pcb pins',len(pcbmap),flush=True)
    print('sch-only comps:',sorted(set(schcomps)-set(pcbcomps)),flush=True)
    print('pcb-only comps:',sorted(set(pcbcomps)-set(schcomps)),flush=True)
    diffs=[]; only_sch=[]; 
    for k,net in sch.items():
        if k not in pcbmap: only_sch.append((k,net))
        elif pcbmap[k]!=net:
            if net.startswith('UNCONNECTED-') and not pcbmap[k]: continue
            diffs.append({'des':k[0],'pin':k[1],'sch':net,'pcb':pcbmap[k]})
    only_pcb=[(k,pcbmap[k]) for k in pcbmap if k not in sch]
    print('pin diffs:',len(diffs),flush=True)
    for d in diffs[:30]: print('  DIFF',d,flush=True)
    print('only_sch pins:',len(only_sch),only_sch[:10],flush=True)
    print('only_pcb pins:',len(only_pcb),only_pcb[:10],flush=True)
    # footprint compare for common comps (sch fp vs pcb footprint field may be None; use pad count)
    res.update({'sch_pins':len(sch),'pcb_pins':len(pcbmap),'sch_comps':sorted(schcomps),'pcb_comps':sorted(pcbcomps),'diffs':diffs,'only_sch':only_sch,'only_pcb':only_pcb,'schcomps_detail':schcomps})
    json.dump(res,open('.work_route_20261205/bridge/B05b4_netcheck_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
