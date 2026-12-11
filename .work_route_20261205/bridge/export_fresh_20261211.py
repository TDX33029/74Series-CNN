#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全量新鲜网表导出 (2026-12-11): 8工程73板, Protel2整段单次取回, 逐份校验后落盘+增量INDEX。持edalock, 只用锁定窗口。"""
import json, os, sys, time, hashlib, re, collections
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
OUTDIR='.work_route_20261205/bridge/netlists_fresh_20261211'
os.makedirs(OUTDIR,exist_ok=True)
bd=json.load(open('.work_route_20261205/board_docs.json',encoding='utf-8'))
INDEXF=os.path.join(OUTDIR,'INDEX.json')
def parse_counts(text):
    t=text.replace('\r\n','\n')
    nets=t.count('\n(\n')
    comps=len(re.findall(r'\n\[\nDESIGNATOR\n',t)) + (1 if t.startswith('[\nDESIGNATOR') else 0)
    if comps==0: comps=t.count('DESIGNATOR\n')
    return comps,nets
def load_index():
    if os.path.exists(INDEXF):
        try: return json.load(open(INDEXF,encoding='utf-8'))
        except Exception: pass
    return {'boards':[],'failed':[]}
def save_index(idx):
    idx['updated_at']=time.strftime('%Y-%m-%d %H:%M:%S')
    json.dump(idx,open(INDEXF,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
with eda_lock(timeout=28800, tag='export-fresh'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    if not win: sys.exit(1)
    def ex(code,timeout=900):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],timeout+300)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    idx=load_index(); done={r['board'] for r in idx.get('boards') or []}
    byproj=collections.defaultdict(list)
    for b,e in bd.items(): byproj[e['proj']].append(b)
    for proj,boards in byproj.items():
        boards=sorted(boards)
        cur=json.loads(ex('var p=await eda.dmt_Project.getCurrentProjectInfo(); return JSON.stringify({u:p&&p.uuid,n:p&&p.name});'))
        print('proj cur',cur,'want',proj[:8],flush=True)
        if cur.get('u')!=proj:
            print(' openProject:',ex('return String(await eda.dmt_Project.openProject("%s"));'%proj),flush=True)
            time.sleep(4)
            cur=json.loads(ex('var p=await eda.dmt_Project.getCurrentProjectInfo(); return JSON.stringify({u:p&&p.uuid,n:p&&p.name});'))
            print(' proj now',cur,flush=True)
        # board list poll
        boards_info=[]
        for i in range(10):
            v=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {name:x.name,pcb:x.pcb&&x.pcb.uuid,pages:(x.schematic&&x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));')
            try: boards_info=json.loads(v) if v else []
            except Exception: boards_info=[]
            if boards_info: break
            time.sleep(5)
        bypcb={b.get('pcb'):b for b in boards_info}
        print(' boards in proj',len(boards_info),flush=True)
        for board in boards:
            if board in done and '--force' not in sys.argv:
                print(board,'skip (indexed)',flush=True); continue
            bi=bypcb.get(bd[board]['pcb'])
            if not bi or not bi.get('pages'):
                print(board,'ERROR no board/pages pcb=',bd[board]['pcb'],flush=True)
                idx['failed']=[r for r in idx.get('failed') or [] if r.get('board')!=board]+[{'board':board,'error':'no board/pages'}]; save_index(idx); continue
            page=bi['pages'][0]['u']
            code=('var tabId=await eda.dmt_EditorControl.openDocument("%s");'
                  'await new Promise(function(r){setTimeout(r,1200);});'
                  'var doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();'
                  'if(!doc||doc.documentType!==1) return JSON.stringify({err:"not sch "+(doc&&doc.documentType)});'
                  'var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2");'
                  'var t=await f.text(); window.__nltab=tabId; return t;')%page
            text=ex(code,timeout=900)
            ex('try{await eda.dmt_EditorControl.closeDocument(window.__nltab);}catch(e){} return "closed";')
            if not isinstance(text,str) or not text.startswith('PROTEL NETLIST 2.0'):
                print(board,'EXPORT FAIL type/len',type(text),len(text) if isinstance(text,str) else '-',flush=True)
                idx['failed']=[r for r in idx.get('failed') or [] if r.get('board')!=board]+[{'board':board,'error':'export fail len=%s'%(len(text) if isinstance(text,str) else None)}]; save_index(idx); continue
            ncomp,nnets=parse_counts(text)
            if nnets==0:
                print(board,'ZERO NET SECTIONS reject',flush=True)
                idx['failed']=[r for r in idx.get('failed') or [] if r.get('board')!=board]+[{'board':board,'error':'zero nets'}]; save_index(idx); continue
            fn=os.path.join(OUTDIR,board+'.enet')
            open(fn,'w',encoding='utf-8',newline='').write(text.replace('\r\n','\n'))
            rec={'board':board,'eda_name':bi.get('name'),'file':board+'.enet','components':ncomp,'nets':nnets,'bytes':len(text.encode('utf-8')),'sha256':hashlib.sha256(text.encode('utf-8')).hexdigest(),'project':proj,'pcb':bd[board]['pcb'],'exported_at':time.strftime('%Y-%m-%d %H:%M:%S')}
            idx['boards']=[r for r in idx.get('boards') or [] if r.get('board')!=board]+[rec]
            idx['failed']=[r for r in idx.get('failed') or [] if r.get('board')!=board]
            idx['boards'].sort(key=lambda r:r['board'])
            save_index(idx); done.add(board)
            print(board,'OK comps',ncomp,'nets',nnets,'bytes',rec['bytes'],flush=True)
    print('ALLDONE boards',len(idx.get('boards') or []),'failed',len(idx.get('failed') or []),flush=True)
    for r in idx.get('failed') or []: print(' FAIL',r,flush=True)
