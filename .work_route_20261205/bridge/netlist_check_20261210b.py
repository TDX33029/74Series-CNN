#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Netlist逐脚核查 v2: 经 connector debug exec 调官方 eda API 分片取 Protel2 文本。
官方桥 49620 未连(实测拒绝), 同一 eda API 经 debug exec 可用。只读, 持edalock。"""
import json, os, sys, time, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
def parse_protel(text):
    m={}
    for part in text.split('\n(\n')[1:]:
        end=part.find('\n)')
        if end<0: continue
        lines=[l.strip() for l in part[:end].split('\n') if l.strip()]
        if not lines: continue
        net=lines[0]
        for ln in lines[1:]:
            tok=ln.split()
            if not tok or '-' not in tok[0]: continue
            des,pin=tok[0].rsplit('-',1); m[(des,pin)]=net
    return m
BOARDS=['B04R_CONV1-11','B05A_POOL1_b1','B05A_POOL1_b4','B06A_CONV2_b7','B08A_FC1_b6','B09A_FC2_b5','B06A_CONV2_b2','B07A_POOL2_b1','B01_SUPERVISOR']
bd=json.load(open('.work_route_20261205/board_docs.json',encoding='utf-8'))
outdir='.work_route_20261205/bridge/netlist_fresh_20261210'; os.makedirs(outdir,exist_ok=True)
res={}
def main():
    win=PF.window(); print('window',win,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],600)
        d=PF.jl(so) or {}
        v=(d.get('result') or {}).get('value')
        return v
    byproj=collections.defaultdict(list)
    for b in BOARDS: byproj[bd[b]['proj']].append(b)
    for proj,boards in byproj.items():
        cur=json.loads(ex('var p=await eda.dmt_Project.getCurrentProjectInfo(); return JSON.stringify({u:p&&p.uuid,n:p&&p.name});'))
        print('proj cur',cur,'want',proj[:8],flush=True)
        if cur.get('u')!=proj:
            okp=ex('return String(await eda.dmt_Project.openProject("%s"));'%proj)
            print(' openProject ->',okp,flush=True); time.sleep(4)
            cur=json.loads(ex('var p=await eda.dmt_Project.getCurrentProjectInfo(); return JSON.stringify({u:p&&p.uuid,n:p&&p.name});'))
            print(' proj now',cur,flush=True)
            if cur.get('u')!=proj:
                for b in boards: res[b]={'error':'project open failed'}
                continue
        # poll boards list (async load K182)
        boards_info=[]
        for i in range(8):
            v=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {name:x.name,sch:x.schematic&&x.schematic.uuid,pcb:x.pcb&&x.pcb.uuid,pages:(x.schematic&&x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));')
            boards_info=json.loads(v) if v else []
            if boards_info: break
            time.sleep(5)
        bypcb={b.get('pcb'):b for b in boards_info}
        print(' boards in proj',len(boards_info),flush=True)
        for board in boards:
            bi=bypcb.get(bd[board]['pcb'])
            if not bi:
                res[board]={'error':'pcb not in project'}; print(board,'NOTFOUND',flush=True); continue
            if not bi.get('pages'):
                res[board]={'error':'no sch pages'}; continue
            page=bi['pages'][0]['u']
            code1=('var tabId=await eda.dmt_EditorControl.openDocument("%s");'
                   'await new Promise(function(r){setTimeout(r,1200);});'
                   'var doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();'
                   'if(!doc||doc.documentType!==1) return JSON.stringify({err:"not sch "+(doc&&doc.documentType),tab:tabId});'
                   'var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2");'
                   'var t=await f.text(); window.__nltext=t; window.__nltab=tabId;'
                   'return JSON.stringify({len:t.length,tab:tabId});')%page
            v1=json.loads(ex(code1))
            print(board,'len',v1.get('len'),v1.get('err',''),flush=True)
            if 'len' not in v1:
                res[board]={'error':str(v1)[:200]}; continue
            text=''
            i=0
            while i<v1['len']:
                chunk=ex('return window.__nltext.slice(%d,%d);'%(i,min(i+20000,v1['len'])))
                if chunk is None: break
                text+=chunk; i+=20000
            ex('try{await eda.dmt_EditorControl.closeDocument(window.__nltab);}catch(e){} return "closed";')
            open(os.path.join(outdir,board+'.enet'),'w',encoding='utf-8',newline='').write(text)
            sch=parse_protel(text)
            dump=json.load(open(f'.work_route_20261205/dumps_now/{board}.json',encoding='utf-8'))
            pcbmap={}
            for c in dump.get('components') or []:
                des=c.get('designator')
                for p in c.get('pads') or []:
                    pin=str(p.get('padNumber') or p.get('pin') or '')
                    pcbmap[(des,pin)]=(p.get('net') or '')
            diffs=[]; only_sch=[]
            for k,net in sch.items():
                if k not in pcbmap: only_sch.append((k,net))
                elif pcbmap[k]!=net:
                    if net.startswith('UNCONNECTED-') and not pcbmap[k]: continue
                    diffs.append({'des':k[0],'pin':k[1],'sch':net,'pcb':pcbmap[k]})
            only_pcb=[k for k in pcbmap if k not in sch]
            res[board]={'eda_name':bi.get('name'),'sch_pins':len(sch),'pcb_pins':len(pcbmap),'diffs':diffs,'only_sch_count':len(only_sch),'only_sch_sample':only_sch[:10],'only_pcb_count':len(only_pcb),'only_pcb_sample':[(k,pcbmap[k]) for k in only_pcb[:10]]}
            print('%s diffs=%d only_sch=%d only_pcb=%d sch=%d pcb=%d'%(board,len(diffs),len(only_sch),len(only_pcb),len(sch),len(pcbmap)),flush=True)
            for d in diffs[:10]: print('   ',d,flush=True)
            json.dump(res,open('.work_route_20261205/bridge/netlist_check_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('DONE')
with eda_lock(timeout=7200, tag='netlist-check2'):
    main()
