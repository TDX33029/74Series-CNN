#!/usr/bin/env python3
"""Async autoRouting orchestrator: kickoff in EDA global, poll until done."""
import sys, os, json, time
ROOT=r'D:\Document\tempPrj\74Series-CNN'
sys.path.insert(0, os.path.join(ROOT,'tools'))
from bridge_run import run
LOG=os.path.join(ROOT,'tools','route_b01','async_progress.jsonl')

def kickoff(nets, idx):
    js = r'''
const nets=__NETS__;
globalThis.__b01_route={status:'running',result:null,err:null,started:Date.now(),batch:__IDX__};
eda.pcb_Document.autoRouting({
  RoutingNets:nets, layers:[1,2,15,16], cornerStyle:0, optimization:1,
  existingPrimitiveMode:'keep'
}).then(r=>{ globalThis.__b01_route.status='done'; globalThis.__b01_route.result=r; })
  .catch(e=>{ globalThis.__b01_route.status='error'; globalThis.__b01_route.err=String(e); });
return 'started';
'''.replace('__NETS__', json.dumps(nets,ensure_ascii=False)).replace('__IDX__',str(idx))
    return run(js, timeout=40)

def poll():
    js = r'''
const s=globalThis.__b01_route;
let l=null,v=null;
try{ l=(await eda.pcb_PrimitiveLine.getAll()).length; }catch(e){}
try{ v=(await eda.pcb_PrimitiveVia.getAll()).length; }catch(e){}
return JSON.stringify({status:s&&s.status,batch:s&&s.batch,result:s&&s.result,err:s&&s.err,
  elapsedMs:s?Date.now()-s.started:null,lineCount:l,viaCount:v});
'''
    return run(js, timeout=40)

# load all routable nets, split into batches of 25
nets=[x['net'] for x in json.load(open(os.path.join(ROOT,'tools','route_b01','routable_nets.json'),encoding='utf-8'))]
batches=[nets[i:i+25] for i in range(0,len(nets),25)]
print('TOTAL nets',len(nets),'batches',len(batches),flush=True)

for idx,b in enumerate(batches):
    r,e=kickoff(b,idx)
    if e:
        rec={'idx':idx,'error':'kickoff:'+e}; open(LOG,'a',encoding='utf-8').write(json.dumps(rec,ensure_ascii=False)+'\n'); print('KICKOFF_ERR',idx,e,flush=True); continue
    print('BATCH',idx,'started, size',len(b),flush=True)
    t0=time.time(); last_state=None
    while True:
        time.sleep(15)
        pr,pe=poll()
        if pe:
            print('POLL_ERR',idx,pe,flush=True); time.sleep(10); continue
        st=json.loads(pr)
        last_state=st
        if st['status'] in ('done','error') or (st.get('elapsedMs') or 0)>900000:
            break
        if int(time.time()-t0)%60<16:
            print('  batch',idx,'elapsed',round((st.get('elapsedMs') or 0)/1000,1),'s lines',st.get('lineCount'),'vias',st.get('viaCount'),flush=True)
    rec={'idx':idx,'size':len(b),'wallSec':round(time.time()-t0,1),'state':last_state,'ts':time.strftime('%H:%M:%S')}
    open(LOG,'a',encoding='utf-8').write(json.dumps(rec,ensure_ascii=False)+'\n')
    print('BATCH',idx,'FINISHED status',last_state.get('status'),'result',last_state.get('result'),'err',last_state.get('err'),
          'lines',last_state.get('lineCount'),'vias',last_state.get('viaCount'),flush=True)
print('ALL_DONE',flush=True)
