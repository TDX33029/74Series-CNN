#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time, base64
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
board='B05A_POOL1_b4'
def parse_protel(text):
    m={}; comps={}
    import re
    for part in text.split('\n[\n')[1:]:
        end=part.find('\n]')
        if end<0: continue
        blk=part[:end]
        dm=re.search(r'DESIGNATOR\n(\S+)',blk)
        if dm: comps[dm.group(1)]=1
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
with eda_lock(timeout=3600, tag='B05b4-netcheck4'):
    proj,pcb=PF.resolve(board); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    page='6b499198b3846a0f'
    v=json.loads(ex('var tabId=await eda.dmt_EditorControl.openDocument("%s"); await new Promise(function(r){setTimeout(r,1200);}); var doc=await eda.dmt_SelectControl.getCurrentDocumentInfo(); if(!doc||doc.documentType!==1) return JSON.stringify({err:"not sch"}); var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2"); var t=await f.text(); window.__nltext=t; window.__nltab=tabId; var b64=btoa(unescape(encodeURIComponent(t))); return JSON.stringify({len:t.length,b64len:b64.length});'%page))
    print('meta',v,flush=True)
    b64=''; i=0; BL=v['b64len']; STEP=30000
    while i<BL:
        chunk=ex('return btoa(unescape(encodeURIComponent(window.__nltext))).slice(%d,%d);'%(i,min(i+STEP,BL)))
        # NOTE: recomputing b64 each time is wasteful but correct; slice of freshly computed string
        if chunk is None: break
        b64+=chunk; i+=STEP
        print(' got',len(b64),flush=True)
    ex('try{await eda.dmt_EditorControl.closeDocument(window.__nltab);}catch(e){} return "closed";')
    text=base64.b64decode(b64).decode('utf-8',errors='replace')
    print('decoded len',len(text),'startswith',repr(text[:60]),flush=True)
    open('.work_route_20261205/bridge/B05b4_fresh4.enet','w',encoding='utf-8',newline='').write(text)
    sch,schcomps=parse_protel(text)
    print('sch pins',len(sch),'sch comps',len(schcomps),flush=True)
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.ready(base,pcb,proj,win)
    snap=PF.snapshot(base)
    pcbcomps={}; pcbmap={}
    for c in snap['components']:
        des=c.get('designator'); pcbcomps[des]=c
        for p in c.get('pads') or []: pcbmap[(des,str(p.get('padNumber') or p.get('pin') or ''))]=(p.get('net') or '')
    print('pcb comps',len(pcbcomps),'pins',len(pcbmap),flush=True)
    print('sch-only comps:',sorted(set(schcomps)-set(pcbcomps)),flush=True)
    print('pcb-only comps:',sorted(set(pcbcomps)-set(schcomps)),flush=True)
    diffs=[]; only_sch=[]
    for k,net in sch.items():
        if k not in pcbmap: only_sch.append((k,net))
        elif pcbmap[k]!=net:
            if net.startswith('UNCONNECTED-') and not pcbmap[k]: continue
            diffs.append({'des':k[0],'pin':k[1],'sch':net,'pcb':pcbmap[k]})
    only_pcb=[(k,pcbmap[k]) for k in pcbmap if k not in sch]
    print('diffs',len(diffs),flush=True)
    for d in diffs[:40]: print('  DIFF',d,flush=True)
    print('only_sch',len(only_sch),only_sch[:12],flush=True)
    print('only_pcb',len(only_pcb),only_pcb[:12],flush=True)
    json.dump({'diffs':diffs,'only_sch':only_sch,'only_pcb':only_pcb,'sch_comps':sorted(schcomps),'pcb_comps':sorted(pcbcomps)},open('.work_route_20261205/bridge/B05b4_netcheck4_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
