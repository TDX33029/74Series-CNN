#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重导出B06 b8/b9/b10原理图网表(Protel2)覆盖fresh目录三份并更新INDEX。持edalock, 只用health首窗口。"""
import json, os, sys, time, hashlib, re
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
OUTDIR='.work_route_20261205/bridge/netlists_fresh_20261211'
BOARDS=['B06A_CONV2_b8','B06A_CONV2_b9','B06A_CONV2_b10']
PROJ='e454e80a3103434389e53635d4a89db0'
bd=json.load(open('.work_route_20261205/board_docs.json',encoding='utf-8'))
def parse_counts(text):
    t=text.replace('\r\n','\n')
    nets=t.count('\n(\n')
    comps=len(re.findall(r'\n\[\nDESIGNATOR\n',t))+(1 if t.startswith('[\nDESIGNATOR') else 0)
    if comps==0: comps=t.count('DESIGNATOR\n')
    return comps,nets
with eda_lock(timeout=3600, tag='export-b06-8910'):
    env=dict(os.environ,MSYS_NO_PATHCONV='1'); env.pop('EDA_WINDOW',None)
    import subprocess
    r=subprocess.run(['easyeda','health'],capture_output=True,env=env,timeout=180)
    d=PF.jl(r.stdout.decode('utf-8',errors='replace'))
    ws=(d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []) if d else []
    assert ws, 'no window'
    win=ws[0]['windowId']; print('win',win,flush=True)
    def ex(code,timeout=600):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],timeout+300)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    print('open B06:',ex('return String(await eda.dmt_Project.openProject("%s"));'%PROJ),flush=True)
    time.sleep(4)
    for i in range(10):
        v=ex('var p=await eda.dmt_Project.getCurrentProjectInfo(); return JSON.stringify({u:p&&p.uuid});')
        try: cur=json.loads(v) if v else {}
        except Exception: cur={}
        print(' cur proj:',cur,flush=True)
        if cur.get('u')==PROJ: break
        print(' reopen B06:',ex('return String(await eda.dmt_Project.openProject("%s"));'%PROJ),flush=True)
        time.sleep(5)
    boards_info=[]
    for i in range(12):
        v=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {name:x.name,pcb:x.pcb&&x.pcb.uuid,pages:(x.schematic&&x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));')
        try: boards_info=json.loads(v) if v else []
        except Exception: boards_info=[]
        if any(b.get('pcb')==bd[BOARDS[0]]['pcb'] for b in boards_info): break
        time.sleep(5)
    bypcb={b.get('pcb'):b for b in boards_info}
    idx=json.load(open(os.path.join(OUTDIR,'INDEX.json'),encoding='utf-8'))
    for board in BOARDS:
        bi=bypcb.get(bd[board]['pcb'])
        assert bi and bi.get('pages'), board
        page=bi['pages'][0]['u']
        code=('var tabId=await eda.dmt_EditorControl.openDocument("%s");'
              'await new Promise(function(r){setTimeout(r,1200);});'
              'var doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();'
              'if(!doc||doc.documentType!==1) return JSON.stringify({err:"not sch "+(doc&&doc.documentType)});'
              'var f=await eda.sch_ManufactureData.getNetlistFile("nl","Protel2");'
              'var t=await f.text(); window.__nltab=tabId; return t;')%page
        text=ex(code,900)
        ex('try{await eda.dmt_EditorControl.closeDocument(window.__nltab);}catch(e){} return "closed";')
        assert isinstance(text,str) and text.startswith('PROTEL NETLIST 2.0'), (board,type(text),str(text)[:120])
        t=text.replace('\r\n','\n')
        ncomp,nnets=parse_counts(t)
        assert nnets>0, board
        data=t.encode('utf-8')
        fn=os.path.join(OUTDIR,board+'.enet')
        open(fn,'wb').write(data)
        rec={'board':board,'eda_name':bi.get('name'),'file':board+'.enet','components':ncomp,'nets':nnets,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'project':PROJ,'pcb':bd[board]['pcb'],'exported_at':time.strftime('%Y-%m-%d %H:%M:%S')}
        idx['boards']=[r0 for r0 in idx['boards'] if r0.get('board')!=board]+[rec]
        idx['boards'].sort(key=lambda r0:r0['board'])
        idx['updated_at']=time.strftime('%Y-%m-%d %H:%M:%S')
        json.dump(idx,open(os.path.join(OUTDIR,'INDEX.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print(board,'OK comps',ncomp,'nets',nnets,'bytes',len(data),flush=True)
    # regenerate INDEX.md
    rows=sorted(idx['boards'],key=lambda r0:r0['board'])
    bad=[]
    for r0 in rows:
        data=open(os.path.join(OUTDIR,r0['file']),'rb').read()
        if hashlib.sha256(data).hexdigest()!=r0['sha256'] or not data.startswith(b'PROTEL NETLIST 2.0') or data.count(b'\n(\n')==0: bad.append(r0['board'])
    print('INDEX verify bad:',bad,flush=True)
    md=['# 74CNN 全系统网表 (Protel2, '+time.strftime('%Y-%m-%d %H:%M:%S')+')','',f"**共 {len(rows)} 块板**，器件 {sum(r0['components'] for r0 in rows)}，网段 {sum(r0['nets'] for r0 in rows)}。经 debug exec 调 eda.getNetlistFile 现场导出，逐份校验 PROTEL 头+网段>0+sha256。B06 b8/b9/b10 于 2026-12-11 修复后重导出覆盖。",'']
    md.append('| 板 | EDA板名 | 器件 | 网 | 字节 | sha256(12) |')
    md.append('|---|---|---:|---:|---:|---|')
    for r0 in rows:
        md.append('| %s | %s | %d | %d | %d | %s |'%(r0['board'],r0.get('eda_name'),r0['components'],r0['nets'],r0['bytes'],r0['sha256'][:12]))
    open(os.path.join(OUTDIR,'INDEX.md'),'w',encoding='utf-8').write('\n'.join(md)+'\n')
    print('INDEX.md regenerated; total boards',len(rows),flush=True)
print('DONE')
