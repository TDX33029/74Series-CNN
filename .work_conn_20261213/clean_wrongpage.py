import subprocess,os,json,time
WIN="a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=600,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print(" OUTtail:",(p.stdout or "")[-500:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
SCH="34935b5642fc0c34"
# 1) clean wrong-page placements: delete the 6 new parts (cascade removes stubs/flags)
targets=[
 ("B01_SUPERVISOR","J20401"),("B02_TIMING","J20501"),("B11-1_BUSFAB","J20601"),
 ("B12-1_HOSTIO","J20701"),("B03-1_MEMORY","J20801"),("B04R_CONV1-1","J20901"),
]
clean={}
for page,des in targets:
    run(["easyeda","doc","switch","--doc",page,"--window",WIN],timeout=300,tag=f"sw-{page}")
    rc,out,err=run(["easyeda","sch","list","--doc",page,"--window",WIN],timeout=300,tag=f"list-{page}")
    i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); comps=(d.get("result") or {}).get("components") or []
    hit=[c for c in comps if c.get("designator")==des]
    print(page,des,"found:",len(hit),[c.get("primitiveId") for c in hit],flush=True)
    for c in hit:
        pid=c.get("primitiveId")
        rc2,out2,err2=run(["easyeda","sch","prim-delete","--ids",pid,"--doc",page,"--window",WIN],timeout=300,tag=f"del-{des}")
        print(" del ok:",rc2==0 and '"ok": true' in out2,flush=True)
    run(["easyeda","sch","save","--doc",page,"--window",WIN],timeout=300,tag=f"save-{page}")
    # verify gone
    rc,out,err=run(["easyeda","sch","list","--doc",page,"--window",WIN],timeout=300,tag=f"verify-{page}")
    i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); comps=(d.get("result") or {}).get("components") or []
    left=[c.get("designator") for c in comps if c.get("designator")==des]
    print(page,des,"LEFT:",left,flush=True)
    clean[des]={"left":left}
json.dump(clean,open(r".work_conn_20261213/plan/bak_new64_20261214/cleanup_wrongpage.json","w",encoding="utf-8"))
print("CLEAN-DONE",flush=True)
