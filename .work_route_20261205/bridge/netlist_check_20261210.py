#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Netlist逐脚核查(2026-12-10): 官方桥fresh导出Protel2 -> 与dumps_now PCB焊盘逐脚比。
只读原理图页(开/关文档), 持edalock。产物 bridge/netlist_check_20261210.json + .enet原文。"""
import json, os, sys, time, urllib.request, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
from edalock import eda_lock
BRIDGE='http://localhost:49620'
def ex(code, timeout=900):
    req=urllib.request.Request(BRIDGE+'/execute', data=json.dumps({'code':code}).encode('utf-8'), headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r: d=json.load(r)
    if not d.get('success'): raise RuntimeError('bridge: %s'%(d.get('error') or d)[:300])
    return d.get('result')
def parse_protel(text):
    m={}
    # net sections: '(' ... lines ... ')'
    body=text
    parts=body.split('\n(\n')
    for part in parts[1:]:
        end=part.find('\n)')
        if end<0: continue
        lines=[l.strip() for l in part[:end].split('\n') if l.strip()]
        if not lines: continue
        net=lines[0]
        for ln in lines[1:]:
            tok=ln.split()
            if not tok: continue
            despin=tok[0]
            if '-' not in despin: continue
            des,pin=despin.rsplit('-',1)
            m[(des,pin)]=net
    return m
BOARDS=['B04R_CONV1-11','B05A_POOL1_b1','B05A_POOL1_b4','B06A_CONV2_b7','B08A_FC1_b6','B09A_FC2_b5','B06A_CONV2_b2','B07A_POOL2_b1','B01_SUPERVISOR']
bd=json.load(open('.work_route_20261205/board_docs.json',encoding='utf-8'))
outdir='.work_route_20261205/bridge/netlist_fresh_20261210'; os.makedirs(outdir,exist_ok=True)
res={}
with eda_lock(timeout=7200, tag='netlist-check'):
    byproj=collections.defaultdict(list)
    for b in BOARDS: byproj[bd[b]['proj']].append(b)
    for proj,boards in byproj.items():
        cur=json.loads(ex('var p=await eda.dmt_Project.getCurrentProjectInfo(); return JSON.stringify({u:p&&p.uuid,n:p&&p.name});'))
        print('proj cur',cur,'want',proj[:8],flush=True)
        if cur.get('u')!=proj:
            okp=ex('return String(await eda.dmt_Project.openProject("%s"))'%proj)
            print(' openProject ->',okp,flush=True); time.sleep(3)
        boards_info=json.loads(ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {name:x.name,sch:x.schematic&&x.schematic.uuid,pcb:x.pcb&&x.pcb.uuid,pages:(x.schematic&&x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));'))
        bypcb={b.get('pcb'):b for b in boards_info}
        print(' boards in proj',len(boards_info),flush=True)
        for board in boards:
            pcb=bd[board]['pcb']; bi=bypcb.get(pcb)
            if not bi:
                res[board]={'error':'pcb uuid not in project boards','pcb':pcb}; print(board,'NOT FOUND',flush=True); continue
            page=bi['pages'][0]['u']
            code='''
            const tabId = await eda.dmt_EditorControl.openDocument("%s");
            await new Promise(function(r){setTimeout(r,1200);});
            const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
            if (!doc || doc.documentType !== 1) return JSON.stringify({err:"not sch page "+(doc&&doc.documentType)});
            let file=null, err=null;
            try { file = await eda.sch_ManufactureData.getNetlistFile("nl","Protel2"); } catch(e){ err=String(e); }
            if (!file) return JSON.stringify({err: err||"no file"});
            const text = await file.text();
            try { await eda.dmt_EditorControl.closeDocument(tabId); } catch(e){}
            return JSON.stringify({text:text});
            '''%page
            r=json.loads(ex(code,timeout=900))
            if 'text' not in r:
                res[board]={'error':str(r)[:200]}; print(board,'EXPORT FAIL',r,flush=True); continue
            text=r['text']
            open(os.path.join(outdir,board+'.enet'),'w',encoding='utf-8',newline='').write(text)
            sch=parse_protel(text)
            # PCB pads fresh dump (scan today)
            dump=json.load(open(f'.work_route_20261205/dumps_now/{board}.json',encoding='utf-8'))
            pcbmap={}
            for c in dump.get('components') or []:
                des=c.get('designator')
                for p in c.get('pads') or []:
                    pin=str(p.get('padNumber') or p.get('pin') or '')
                    pcbmap[(des,pin)]=(p.get('net') or '')
            diffs=[]; only_sch=[]; only_pcb=0
            for k,net in sch.items():
                if k not in pcbmap: only_sch.append((k,net))
                elif (pcbmap[k] or '')!=(net or ''):
                    # UNCONNECTED sch net vs empty pcb net = equivalent unused
                    if net.startswith('UNCONNECTED-') and not pcbmap[k]: continue
                    diffs.append({'des':k[0],'pin':k[1],'sch':net,'pcb':pcbmap[k]})
            for k in pcbmap:
                if k not in sch: only_pcb+=1
            res[board]={'eda_name':bi.get('name'),'sch_pins':len(sch),'pcb_pins':len(pcbmap),'diffs':diffs,'only_sch_count':len(only_sch),'only_sch_sample':only_sch[:10],'only_pcb_count':only_pcb}
            print('%s diffs=%d only_sch=%d only_pcb=%d sch=%d pcb=%d'%(board,len(diffs),len(only_sch),only_pcb,len(sch),len(pcbmap)),flush=True)
            for d in diffs[:10]: print('   ',d,flush=True)
            json.dump(res,open('.work_route_20261205/bridge/netlist_check_20261210.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('DONE')
