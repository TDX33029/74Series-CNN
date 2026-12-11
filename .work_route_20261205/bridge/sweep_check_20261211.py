#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批扫描v2: 逐板子进程跑check_board(双重建+DRC), 解析counts行+无效警告, 每板刷新window id。"""
import json, os, sys, subprocess, re, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
bd=json.load(open(ROOT+'/.work_route_20261205/board_docs.json',encoding='utf-8'))
boards=[b for b in bd if b!='B01_SUPERVISOR']
OUT=ROOT+'/.work_route_20261205/bridge/sweep_20261211.json'
results={}
if os.path.exists(OUT):
    try: results=json.load(open(OUT,encoding='utf-8'))
    except Exception: results={}
def refresh_win():
    env=dict(os.environ,MSYS_NO_PATHCONV='1'); env.pop('EDA_WINDOW',None)
    r=subprocess.run(['easyeda','health'],capture_output=True,env=env,timeout=180,cwd=ROOT)
    d=PF.jl(r.stdout.decode('utf-8',errors='replace'))
    ws=(d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []) if d else []
    return ws[0]['windowId'] if ws else None
for board in boards:
    if results.get(board,{}).get('valid'):
        print(board,'skip valid',flush=True); continue
    win=None
    for attempt in range(3):
        win=refresh_win()
        if win: break
        print(board,'no window, wait 20s (attempt',attempt,')',flush=True); time.sleep(20)
    if not win:
        # 连接器楔死自愈: 杀EDA进程重开(用户已授权完全使用EDA), 板间边界安全点
        print(board,'window lost -> restarting EDA',flush=True)
        subprocess.run(['taskkill','/IM','lceda-pro.exe','/F'],capture_output=True,timeout=120)
        time.sleep(5)
        subprocess.Popen([r'C:\Program Files\lceda-pro\lceda-pro.exe'])
        for attempt in range(24):
            time.sleep(10); win=refresh_win()
            if win: break
        print(board,'after restart win=',win,flush=True)
    if not win:
        results[board]={'valid':False,'error':'no window after retries'}
        json.dump(results,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print(board,'ABORT no window',flush=True); break
    env=dict(os.environ,MSYS_NO_PATHCONV='1',EDA_WINDOW=win,PYTHONIOENCODING='utf-8')
    logf=open(ROOT+f'/.work_route_20261205/bridge/sweep_{board}.log','w',encoding='utf-8')
    try:
        r=subprocess.run([sys.executable,'-X','utf8',ROOT+'/.work_route_20261205/bridge/check_board_20261210.py',board],capture_output=True,text=True,env=env,timeout=1200,cwd=ROOT)
        out=(r.stdout or '')+(r.stderr or '')
    except subprocess.TimeoutExpired as e:
        out=((e.stdout or b'').decode('utf-8',errors='replace') if isinstance(e.stdout,bytes) else (e.stdout or ''))+'\nTIMEOUT'
        r=None
    logf.write(out); logf.close()
    m=re.search(r"counts (\{.*?\}) nviol",out)
    counts=None
    if m:
        try: counts=json.loads(m.group(1))
        except Exception: counts=None
    invalid=(counts is None) or (counts=={} and 'DRC 无有效输出' in out)
    # breakdown lines for residual nets
    top=[]
    for mm in re.finditer(r"^\s*(\d+) \('([^']+)', '([^']*)'.*?\|\s*(.*)$",out,flags=re.M):
        top.append([mm.group(2),mm.group(3),int(mm.group(1)),mm.group(4)[:120]])
    if invalid:
        results[board]={'valid':False,'counts':counts,'tail':out[-400:]}
        print(board,'INVALID counts',counts,flush=True)
    else:
        results[board]={'valid':True,'counts':counts,'top':top[:10]}
        print(board,'OK counts',counts,flush=True)
    json.dump(results,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
clean=[b for b,r in results.items() if r.get('valid') and not r.get('counts')]
print('SWEEP2 DONE strict-clean',len(clean),'of',len(results),flush=True)
for b,r in sorted(results.items()):
    if not (r.get('valid') and not r.get('counts')):
        print(' ',b,r.get('counts'),'valid=',r.get('valid'))
