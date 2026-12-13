import subprocess,os,json,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=900,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print((p.stdout or "")[-500:],(p.stderr or "")[-300:],flush=True)
    return p.returncode,p.stdout,p.stderr
# list vias
rc,out,err=run(["easyeda","pcb","via-list","--doc",PCB,"--window",WIN],timeout=300,tag="via-list")
d=json.loads(out); r=d.get("result") or d
vias=r.get("vias") or (r if isinstance(r,list) else [])
print("vias on board:",len(vias),flush=True)
if vias: print("sample via:",json.dumps(vias[0],ensure_ascii=False)[:400],flush=True)
# ids
def vid(v):
    return v.get("id") or v.get("primitiveId") or v.get("Id") or ""
ids=[vid(v) for v in vias if vid(v)]
print("ids:",len(ids),flush=True)
CH=50; fails=[]
for ci in range(0,len(ids),CH):
    sub=ids[ci:ci+CH]
    rc,out,err=run(["easyeda","pcb","via-modify","--ids",",".join(sub),"--hole","12","--diameter","14","--doc",PCB,"--window",WIN],timeout=600,tag=f"via-modify{ci//CH}")
    ok = rc==0 and '"ok": true' in out
    print("  ok:",ok,flush=True)
    if not ok: fails.append(ci//CH)
print("VIA RESIZE DONE fails:",fails,flush=True)
json.dump({"fails":fails,"total":len(ids)},open(r".work_conn_20261213/plan/viaresize_result.json","w",encoding="utf-8"))
# save + reload
run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="save")
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="reload")
# re-list to confirm diameter
rc,out,err=run(["easyeda","pcb","via-list","--doc",PCB,"--window",WIN],timeout=300,tag="via-list2")
try:
    d=json.loads(out); r=d.get("result") or d
    v2=r.get("vias") or (r if isinstance(r,list) else [])
    import collections
    cc=collections.Counter(str(v.get("diameter")) for v in v2)
    print("diameter histogram:",dict(cc),flush=True)
    cc2=collections.Counter(str(v.get("holeDiameter")) for v in v2)
    print("hole histogram:",dict(cc2),flush=True)
except Exception as e: print("parse2 err",e)
