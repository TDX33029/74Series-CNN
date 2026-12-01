import json, urllib.request
URL='http://127.0.0.1:49620/execute'
def post(code):
    req=urllib.request.Request(URL,data=json.dumps({'code':code}).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=200) as f: return json.loads(f.read().decode())
r=post("const r=await eda.pcb_Drc.check(true,false,true); return JSON.stringify(r);")
obj=json.loads(r['result']); ids=set()
for cat in obj:
    if 'Clearance' not in str(cat.get('name','')): continue
    for sub in cat.get('list',[]):
        for it in sub.get('list',[]):
            for k in ('obj1','obj2'):
                if str((it.get(k) or {}).get('typeName','')).lower()=='teardrop':
                    oid=((it.get('explanation',{}) or {}).get('errData',{}) or {}).get(k)
                    if oid: ids.add(oid)
print('ids',len(ids))
if ids:
    code=("const ids=%s;let ok=0;for(const id of ids){if(await eda.pcb_PrimitiveRegion.delete(id))ok++;}return ok;")%json.dumps(sorted(ids))
    print('deleted',post(code))
r=post("const r=await eda.pcb_Drc.check(true,false,true); const arr=Array.isArray(r)?r:[]; return JSON.stringify(arr.map(c=>({n:c.name,v:(c.list||[]).reduce((s,x)=>s+((x.list?x.list.length:0)),0)})));")
print('drc no save',r['result'])
