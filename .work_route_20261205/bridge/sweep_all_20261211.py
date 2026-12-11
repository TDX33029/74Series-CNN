#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批新鲜DRC扫描(只读): 逐板 项目切换->开页->ready->原生DRC(验createdAt新鲜+counts键)。
用法: EDA_WINDOW=<id> python sweep_all_20261211.py"""
import json, os, sys, time, collections, datetime
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
bd=json.load(open(ROOT+'/.work_route_20261205/board_docs.json',encoding='utf-8'))
boards=[b for b in bd if b!='B01_SUPERVISOR']
OUT=ROOT+'/.work_route_20261205/bridge/sweep_20261211.json'
results={}
if os.path.exists(OUT):
    try: results=json.load(open(OUT,encoding='utf-8'))
    except Exception: results={}
with eda_lock(timeout=14400, tag='sweep-all'):
    win=PF.window(); print('win LOCKED',win,'boards',len(boards),flush=True)
    curproj=None
    for board in boards:
        if board in results and results[board].get('valid'):
            print(board,'skip (already valid)',flush=True); continue
        proj,pcb=PF.resolve(board)
        t_start=datetime.datetime.now(datetime.timezone.utc)
        try:
            if curproj!=proj:
                PF.call(['project','open','--project-uuid',proj,'--allow-discard-unsaved','--skip-version-check','--window',win],900)
                time.sleep(3); curproj=proj
            PF.open_doc_api(pcb,win)
            base=['--doc',pcb,'--project',proj,'--window',win]
            n=PF.ready(base,pcb,proj,win)
            # 双重建强制铺铜物化+文档变脏, 使DRC真正重算(否则未改动板返回缓存旧时间戳)
            PF.call(['pcb','pour-rebuild']+base,1200); PF.save_ok(base)
            PF.call(['pcb','pour-rebuild']+base,1200); PF.save_ok(base)
            PF.focus()
            rc,so=PF.call(['pcb','drc','--json','--timeout','900']+base,1200)
            d=PF.jl(so); ok=PF.drc_ok(d) if d else False
            rec={'valid':False,'rc':rc}
            if ok:
                res=d.get('result') or d
                ca=res.get('createdAt') or ''
                fresh=False
                try:
                    cdt=datetime.datetime.fromisoformat(ca.replace('Z','+00:00'))
                    fresh=cdt>=t_start-datetime.timedelta(seconds=120)
                except Exception: fresh=False
                counts=res.get('counts') or {}
                vs=res.get('violations') or []
                bynet=collections.Counter((v.get('net'),v.get('rule')) for v in vs)
                rec={'valid':bool(fresh),'fresh':fresh,'createdAt':ca,'passed':res.get('passed'),'counts':counts,'nviol':len(vs),'top':[[list(k),v] for k,v in bynet.most_common(8)],'ready':n}
            else:
                rec['tail']=(so or '')[-300:]
            results[board]=rec
            print(board,'valid' if rec.get('valid') else 'INVALID','counts',rec.get('counts'),flush=True)
        except Exception as e:
            results[board]={'valid':False,'error':str(e)[:300]}
            print(board,'ERROR',str(e)[:200],flush=True)
        json.dump(results,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    clean=[b for b,r in results.items() if r.get('valid') and not r.get('counts')]
    print('SWEEP DONE clean(strict {}):',len(clean),'of',len(results),flush=True)
    for b,r in sorted(results.items()):
        if not (r.get('valid') and not r.get('counts')):
            print(' ',b,r.get('counts'),r.get('top','') if r.get('valid') else ('INVALID '+str(r.get('error') or r.get('tail') or '')[:80]))
print('DONE')
