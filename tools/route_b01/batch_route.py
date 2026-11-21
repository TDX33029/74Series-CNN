#!/usr/bin/env python3
"""Route one batch of nets. Usage: python batch_route.py <batch.json> <result.json>"""
import sys, os, json, time
ROOT=r'D:\Document\tempPrj\74Series-CNN'
sys.path.insert(0, os.path.join(ROOT,'tools'))
from bridge_run import run
batch_path, out_path = sys.argv[1], sys.argv[2]
nets = json.load(open(batch_path, encoding='utf-8'))
js = r'''
const nets=__NETS__;
const t0=Date.now();
let result=null,err=null;
try{
  result=await eda.pcb_Document.autoRouting({
    RoutingNets:nets,
    layers:[1,2,15,16],
    cornerStyle:0,
    optimization:1,
    existingPrimitiveMode:'keep'
  });
}catch(e){ err=String(e); }
let l=null,v=null;
try{ l=(await eda.pcb_PrimitiveLine.getAll()).length; }catch(e){}
try{ v=(await eda.pcb_PrimitiveVia.getAll()).length; }catch(e){}
return JSON.stringify({elapsedMs:Date.now()-t0,result,err,lineCount:l,viaCount:v});
'''.replace('__NETS__', json.dumps(nets, ensure_ascii=False))
t0=time.time()
res,err=run(js,timeout=170)
payload={'batchSize':len(nets),'wallSec':round(time.time()-t0,1),'response':res,'err':err}
json.dump(payload,open(out_path,'w',encoding='utf-8'),ensure_ascii=False)
print('wallSec=%.1f err=%s' % (payload['wallSec'],err))
print('response=',res)
