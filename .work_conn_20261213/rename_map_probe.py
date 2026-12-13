import subprocess,os,json,time,re
WIN="a821d27e-1b69-4d4f-8f62-5f129820a946"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=900):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
def parse(out):
    i=out.find('{')
    if i<0: return None
    d,_=json.JSONDecoder().raw_decode(out[i:])
    return d
pages=["B01_SUPERVISOR","B02_TIMING","B03-1_MEMORY","B03-2_MEMORY","B03-3_MEMORY","B03-4_MEMORY","B03-5_MEMORY","B03-6_MEMORY","B03-7_MEMORY","B03-8_MEMORY","B04R_CONV1-1","B04R_CONV1-2","B04R_CONV1-3","B04R_CONV1-4","B04R_CONV1-5","B04R_CONV1-6","B04R_CONV1-7","B04R_CONV1-8","B04R_CONV1-9","B04R_CONV1-10","B04R_CONV1-11","B11-1_BUSFAB","B11-2_BUSFAB","B12-1_HOSTIO","B12-2_HOSTIO","B12-3_HOSTIO"]
mapping={}
for pg in pages:
    rc,out,err=run(["easyeda","sch","list","--page",pg,"--window",WIN],timeout=600)
    d=parse(out)
    comps=((d or {}).get("result") or {}).get("components") or []
    js=[c for c in comps if (c.get("designator") or "").startswith("J")]
    print(pg,"rc",rc,"J:",[(c.get("designator"),c.get("primitiveId")) for c in js],flush=True)
    for c in js: mapping[c.get("designator")]={"page":pg,"primitiveId":c.get("primitiveId")}
    if not js: print("  !! no J; stdout tail:",out[-600:],err[-300:],flush=True)
json.dump(mapping,open(r".work_conn_20261213/plan/rename_map_live.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("saved",len(mapping))
# PCB current designators
rc,out,err=run(["easyeda","pcb","list","--doc","d37f0e53933ec064","--window",WIN,"--include-bbox"],timeout=600)
d=parse(out); comps=((d or {}).get("result") or {}).get("components") or []
js2=[c for c in comps if (c.get("designator") or "").startswith("J")]
print("PCB J count",len(js2))
for c in sorted(js2,key=lambda c:c.get("designator") or ""):
    print(c.get("designator"),c.get("primitiveId") or c.get("id"))
json.dump(js2,open(r".work_conn_20261213/plan/pcb_J_live.json","w",encoding="utf-8"),ensure_ascii=False)
