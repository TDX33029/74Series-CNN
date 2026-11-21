#!/usr/bin/env python3
"""只读诊断:逐板 openDocument + 真DRC,确认4问题板当前EDA状态。不改动任何器件。"""
import sys, os, json, time
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(BASE, 'tools')
sys.path.insert(0, TOOLS)
import eda_lock
from bridge_run import run

B06 = os.path.join(TOOLS, 'B06_batch')
HEALTH = open(os.path.join(B06, 'health.js'), encoding='utf-8').read()
OPEN = open(os.path.join(B06, 'open_doc.js'), encoding='utf-8').read()
DRC_JS = r"""
const TARGET='__UUID__';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== TARGET) return JSON.stringify({__error:'wrong doc', current:(doc&&doc.uuid)||null});
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const cats = arr.map(c=>({name:c.name, n:(c.list||[]).reduce((s,sub)=>s+((sub.list?sub.list.length:0)),0)}));
const detail=[];
for(const cat of arr){ if(String(cat.name).indexOf('Connection')>=0) continue;
  for(const s of (cat.list||[])) for(const it of (s.list||[]).slice(0,30)){
    detail.push({sub:s.name, o1:(it.obj1&&it.obj1.suffix)||it.obj1Suffix, o2:(it.obj2&&it.obj2.suffix)||it.obj2Suffix,
      d:(it.explanation&&it.explanation.param&&it.explanation.param.minDistance)||(it.errData&&it.errData.minDistance)});
  }}
return JSON.stringify({cats, detail});
"""
BOARDS = [
    ('B04-2_CONV1', open(os.path.join(TOOLS,'b04_batch','data','B04-2_CONV1_board.json'),encoding='utf-8').read()),
    ('B06-3_CONV2', open(os.path.join(B06,'data','B06-3_CONV2_board.json'),encoding='utf-8').read()),
    ('B06-4_CONV2', open(os.path.join(B06,'data','B06-4_CONV2_board.json'),encoding='utf-8').read()),
    ('B06-5_CONV2', open(os.path.join(B06,'data','B06-5_CONV2_board.json'),encoding='utf-8').read()),
]

def jr(js, tries=4):
    last=''
    for i in range(1,tries+1):
        res,err=run(js,timeout=120)
        if not err and res: return True,res
        last=str(err); print('  retry%d %s'%(i,last[:120]),flush=True); time.sleep(8)
    return False,last

def main():
    rc=eda_lock.acquire(timeout=600)
    if rc!=0: print('LOCK_FAIL'); sys.exit(2)
    results={}
    try:
        for name,raw in BOARDS:
            uuid=json.loads(raw)['doc']['uuid']
            print('===== %s uuid=%s ====='%(name,uuid),flush=True)
            ok,h=jr(HEALTH)
            if not ok: results[name]={'err':'health'}; continue
            ok,o=jr(OPEN.replace('__UUID__',uuid))
            if not ok: results[name]={'err':'open'}; continue
            try:
                od=json.loads(o)
                if not od.get('uuidMatch'):
                    results[name]={'err':'uuid-mismatch','open':o[:200]}; continue
            except Exception: pass
            ok,r=jr(DRC_JS.replace('__UUID__',uuid),tries=5)
            if not ok: results[name]={'err':'drc','raw':r[:200]}; continue
            d=json.loads(r)
            if d.get('__error'): results[name]={'err':d}; continue
            cats=d.get('cats') or []
            det=d.get('detail') or []
            cl=0
            for c in cats:
                if 'Clearance' in str(c['name']): cl=c['n']
            results[name]={'clearance':cl,'cats':cats,'detail':det[:20]}
            print('  Clearance=%d  cats=%s'%(cl,[(c['name'],c['n']) for c in cats]),flush=True)
            for x in det[:20]: print('    %s %s<->%s d=%s'%(x.get('sub'),x.get('o1'),x.get('o2'),x.get('d')),flush=True)
    finally:
        eda_lock.release()
    json.dump(results,open(os.path.join(TOOLS,'diag_4boards_drc_result.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=2)
    print('=== 汇总 ===')
    for n,r in results.items(): print(n, 'Clearance='+str(r.get('clearance')) if 'clearance' in r else r)

if __name__=='__main__': main()
