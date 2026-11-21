#!/usr/bin/env python3
"""Route generated batches sequentially, logging each result to JSONL."""
import sys, os, json, time
ROOT=r'D:\Document\tempPrj\74Series-CNN'
sys.path.insert(0, os.path.join(ROOT,'tools'))
from bridge_run import run
LOG=os.path.join(ROOT,'tools','route_b01','batch_progress.jsonl')
meta=json.load(open(os.path.join(ROOT,'tools','route_b01','batches','meta.json'),encoding='utf-8'))
# only first 10 batches (pads<=50); big nets handled separately
for m in meta[:10]:
    idx=m['idx']
    nets=json.load(open(os.path.join(ROOT,m['file']),encoding='utf-8'))
    js = r'''
const nets=__NETS__;
const t0=Date.now();
let result=null,err=null;
try{
  result=await eda.pcb_Document.autoRouting({
    RoutingNets:nets, layers:[1,2,15,16], cornerStyle:0, optimization:1,
    existingPrimitiveMode:'keep'
  });
}catch(e){ err=String(e); }
let l=null,v=null;
try{ l=(await eda.pcb_PrimitiveLine.getAll()).length; }catch(e){}
try{ v=(await eda.pcb_PrimitiveVia.getAll()).length; }catch(e){}
return JSON.stringify({elapsedMs:Date.now()-t0,result,err,lineCount:l,viaCount:v});
'''.replace('__NETS__', json.dumps(nets,ensure_ascii=False))
    t0=time.time()
    res,err=run(js,timeout=170)
    rec={'idx':idx,'size':m['size'],'pads':m['pads'],'wallSec':round(time.time()-t0,1),
         'response':res,'err':err,'ts':time.strftime('%H:%M:%S')}
    with open(LOG,'a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+'\n')
    print('BATCH',idx,'size',m['size'],'wall',rec['wallSec'],'err',err,'resp',res,flush=True)
print('ALL_DONE',flush=True)
