#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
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
        if not dm: continue
        comps[dm.group(1)]=1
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
with eda_lock(timeout=3600, tag='B05b4-netcheck3'):
    proj,pcb=PF.resolve(board); win=PF.window()
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value'), so
    ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
    time.sleep(3)
    page='6b499198b3846a0f'
    # single-shot: write to window var then return whole text once
    code=('var tabId=await eda.dmt_EditorControl.openDocument("%s");'
          'await new Promise(function(r){setTimeout(r,1200);});'
          'var doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();'
          'if(!doc||doc.documentType!==1) return JSON.stringify({err:"not sch"});'
          'var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2");'
          'var t=await f.text(); window.__nltab=tabId;'
          'return t;')%page
    v,raw=ex(code)
    print('type',type(v),'len',len(v) if isinstance(v,str) else v,flush=True)
    if isinstance(v,str) and len(v)>10000:
        text=v
    else:
        print('single-shot failed, raw tail:',(raw or '')[-500:],flush=True)
        # fallback: use previous file + slice API via length-prefixed JSON chunks (no escape issues: return JSON.stringify of slice)
        text=''
    if text:
        open('.work_route_20261205/bridge/B05b4_fresh3.enet','w',encoding='utf-8',newline='').write(text)
        ex('try{await eda.dmt_EditorControl.closeDocument(window.__nltab);}catch(e){} return "closed";')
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
        json.dump({'diffs':diffs,'only_sch':only_sch,'only_pcb':only_pcb,'sch_comps':sorted(schcomps),'pcb_comps':sorted(pcbcomps)},open('.work_route_20261205/bridge/B05b4_netcheck3_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
