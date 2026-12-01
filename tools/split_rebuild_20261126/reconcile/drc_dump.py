import json, urllib.request, sys
url='http://127.0.0.1:49620/execute'
code="const r=await eda.pcb_Drc.check(true,false,true); return JSON.stringify(r);"
req=urllib.request.Request(url,data=json.dumps({'code':code}).encode(),headers={'Content-Type':'application/json'})
with urllib.request.urlopen(req,timeout=180) as f:
    d=json.loads(f.read().decode())
raw=d['result']
obj=json.loads(raw)
open(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\b1_drc_raw.json','w',encoding='utf-8').write(json.dumps(obj,ensure_ascii=False,indent=1))
print('categories',[(x.get('name'), sum(len(s.get('list',[])) for s in x.get('list',[]))) for x in obj])
