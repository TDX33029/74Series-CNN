#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批最终扫描 v2(2026-12-12): 逐板check_board(双重建+DRC), 73板强制全跑(含B01)。
用户已授权完全控制EDA: 窗口丢失/板无效时自动重启EDA应用(taskkill lceda-pro+重开+轮询健康)并重试该板一次。
解析counts兼容单引号dict(ast.literal_eval回退)。断点续跑: 已valid板跳过。"""
import json, os, sys, subprocess, re, time, ast
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
bd=json.load(open(ROOT+'/.work_route_20261205/board_docs.json',encoding='utf-8'))
boards=list(bd.keys())
OUT=ROOT+'/.work_route_20261205/bridge/sweep_final_20261212.json'
results={}
if os.path.exists(OUT):
    try: results=json.load(open(OUT,encoding='utf-8'))
    except Exception: results={}
def refresh_win():
    env=dict(os.environ,MSYS_NO_PATHCONV='1'); env.pop('EDA_WINDOW',None)
    try:
        r=subprocess.run(['easyeda','health'],capture_output=True,env=env,timeout=120,cwd=ROOT)
        d=PF.jl(r.stdout.decode('utf-8',errors='replace'))
    except Exception:
        return None
    ws=(d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []) if d else []
    ours=[w for w in ws if ((w.get('context') or {}).get('projectName')!='BM1746N1')]
    if not ours: return None
    elect=[w for w in ours if (((w.get('host') or {}).get('kind')=='electron'))]
    return (elect[0] if elect else ours[0])['windowId']
def restart_eda():
    print('  restarting EDA...',flush=True)
    subprocess.run(['taskkill','/IM','lceda-pro.exe','/F'],capture_output=True,timeout=120)
    time.sleep(5)
    subprocess.Popen([r'C:\Program Files\lceda-pro\lceda-pro.exe'])
    for i in range(24):
        time.sleep(10); w=refresh_win()
        if w:
            print('  EDA restarted, window',w,flush=True); return w
    return None
def get_win():
    for attempt in range(3):
        w=refresh_win()
        if w: return w
        print('  no window, wait 15s (attempt',attempt,')',flush=True); time.sleep(15)
    return restart_eda()
def parse_counts(out):
    m=re.search(r"counts (\{.*?\}) nviol",out)
    if not m: return None
    s=m.group(1)
    try: return json.loads(s)
    except Exception:
        try: return ast.literal_eval(s)
        except Exception: return None
def run_board(board,win):
    env=dict(os.environ,MSYS_NO_PATHCONV='1',EDA_WINDOW=win,PYTHONIOENCODING='utf-8')
    logf=open(ROOT+f'/.work_route_20261205/bridge/sweepf_{board}.log','w',encoding='utf-8')
    try:
        r=subprocess.run([sys.executable,'-X','utf8',ROOT+'/.work_route_20261205/bridge/check_board_20261210.py',board],capture_output=True,text=True,env=env,timeout=1200,cwd=ROOT)
        out=(r.stdout or '')+(r.stderr or '')
    except subprocess.TimeoutExpired as e:
        out=((e.stdout or b'').decode('utf-8',errors='replace') if isinstance(e.stdout,bytes) else (e.stdout or ''))+'\nTIMEOUT'
    logf.write(out); logf.close()
    counts=parse_counts(out)
    invalid=(counts is None) or (counts=={} and 'DRC 无有效输出' in out)
    top=[]
    for mm in re.finditer(r"^\s*(\d+) \('([^']+)', '([^']*)'.*?\|\s*(.*)$",out,flags=re.M):
        top.append([mm.group(2),mm.group(3),int(mm.group(1)),mm.group(4)[:120]])
    return counts,invalid,top,out
stop=False
for board in boards:
    if results.get(board,{}).get('valid'):
        print(board,'skip valid',flush=True); continue
    done=False
    for attempt in range(2):
        win=get_win()
        if not win:
            results[board]={'valid':False,'error':'window unrecoverable after EDA restart'}
            json.dump(results,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
            print(board,'STOP: window unrecoverable',flush=True); stop=True; break
        print(board,'attempt',attempt,'window',win,flush=True)
        counts,invalid,top,out=run_board(board,win)
        if invalid:
            results[board]={'valid':False,'counts':counts,'tail':out[-400:]}
            json.dump(results,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
            print(board,'INVALID counts',counts,'(attempt',attempt,')',flush=True)
            if attempt==0:
                w2=restart_eda()
                if not w2:
                    print(board,'STOP: restart failed on retry',flush=True); stop=True; break
                continue
        else:
            results[board]={'valid':True,'counts':counts,'top':top[:10]}
            json.dump(results,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
            print(board,'OK counts',counts,flush=True); done=True; break
    if stop: break
clean=[b for b,r in results.items() if r.get('valid') and not r.get('counts')]
print('FINAL SWEEP DONE strict-clean',len(clean),'of',len(results),flush=True)
for b,r in sorted(results.items()):
    if not (r.get('valid') and not r.get('counts')):
        print(' ',b,r.get('counts'),'valid=',r.get('valid'))
