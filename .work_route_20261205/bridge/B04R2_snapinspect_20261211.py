#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, sys, time
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work')); sys.path.insert(0, os.path.join(ROOT,'.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock
with eda_lock(timeout=1800, tag='B04R2-inspect'):
    win=PF.window(); print('win LOCKED',win,flush=True)
    def ex(code):
        rc,so=PF.call(['debug','exec','--window',win,'--timeout','300','--code',code],900)
        return (PF.jl(so) or {}).get('result',{}).get('value')
    # current project/boards via API (poll until non-empty)
    for i in range(10):
        v=ex('var b=await eda.dmt_Board.getAllBoardsInfo(); return JSON.stringify(b.map(function(x){return {n:x.name,pcb:x.pcb&&x.pcb.uuid,sch:x.schematic&&x.schematic.uuid,pages:(x.schematic&&x.schematic.page||[]).length};}));')
        try: boards=json.loads(v)
        except Exception: boards=[]
        print('poll',i,'boards',len(boards),flush=True)
        if boards: break
        time.sleep(5)
    for b in boards: print(' ',b,flush=True)
    # component list of f074 doc: designators by prefix
    proj,pcb=PF.resolve('B04R_CONV1-2')
    base=['--doc',pcb,'--project',proj,'--window',win]
    PF.open_doc_api(pcb,win); PF.ready(base,pcb,proj,win)
    snap=PF.snapshot(base)
    import collections
    pref=collections.Counter()
    for c in snap['components']:
        d=c.get('designator') or ''
        import re
        m=re.match(r'([A-Z]+)',d); pref[m.group(1) if m else d]+=1
    print('prefix counts:',dict(pref),flush=True)
    print('J-like:',[c.get('designator') for c in snap['components'] if (c.get('designator') or '').startswith('J')],flush=True)
    print('outline:',json.dumps(snap.get('outline'))[:300],flush=True)
print('DONE')
