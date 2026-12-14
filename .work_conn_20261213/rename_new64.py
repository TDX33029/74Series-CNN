import subprocess,os,json,time
WIN="a1e2f6c1-dcae-48a0-af03-8066f1a7445e"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=600,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print(" OUTtail:",(p.stdout or "")[-500:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
jobs=[
 ("J20401","B05_POOL1_EXT","a61a70d090b08d32","new64-B05","ece221f10c3314a7"),
 ("J20501","B06_CONV2_EXT","256bb482ac67ef1c","new64-B06","45a986b180956a2b"),
 ("J20601","B07_POOL2_EXT","5f100c82108acbb2","new64-B07","e012a972a5cedfed"),
 ("J20701","B08_FC1_EXT","33e7ed3568350a0d","new64-B08","68b70c7262178457"),
 ("J20801","B09_FC2_EXT","e4c5904d2d3e09f4","new64-B09","7d3380c802919d10"),
 ("J20901","B10_ARGMAX_EXT","eea7caf6801dfbd1","new64-B10","0a380ad6d304272f"),
]
res={}
for old,page,puuid,uid,pcbpid in jobs:
    # find sch primitiveId live
    run(["easyeda","doc","switch","--doc",puuid,"--window",WIN],timeout=300,tag=f"sw-{page}")
    rc,out,err=run(["easyeda","sch","list","--doc",puuid,"--window",WIN],timeout=300,tag=f"list-{page}")
    i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); comps=(d.get("result") or {}).get("components") or []
    hit=[c for c in comps if c.get("designator")==old]
    print(old,"found",len(hit),[c.get("primitiveId") for c in hit],flush=True)
    ok=False
    for c in hit:
        pid=c.get("primitiveId")
        rc2,out2,err2=run(["easyeda","sch","modify","--id",pid,"--designator",page,"--doc",puuid,"--window",WIN],timeout=300,tag=f"sch-ren-{old}")
        ok = rc2==0 and '"ok": true' in out2
        print(" sch ok:",ok,out2[:300].replace("\n"," "),flush=True)
    run(["easyeda","sch","save","--doc",puuid,"--window",WIN],timeout=300,tag=f"sch-save-{page}")
    # verify sch
    rc,out,err=run(["easyeda","sch","list","--doc",puuid,"--window",WIN],timeout=300,tag=f"verify-{page}")
    i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); comps=(d.get("result") or {}).get("components") or []
    desks=[c.get("designator") for c in comps if c.get("designator") in (old,page)]
    print(old,"-> sch designators now:",desks,flush=True)
    # pcb rename
    rc3,out3,err3=run(["easyeda","pcb","modify","--id",pcbpid,"--patch",json.dumps({"designator":page}),"--doc",PCB,"--window",WIN],timeout=300,tag=f"pcb-ren-{old}")
    print(" pcb ok:",rc3==0 and '"ok": true' in out3,out3[:300].replace("\n"," "),flush=True)
    res[old]={"page":page,"sch_ok":ok,"sch_now":desks,"pcb_rc":rc3}
    json.dump(res,open(r".work_conn_20261213/plan/bak_new64_20261214/rename_result.json","w",encoding="utf-8"),ensure_ascii=False)
run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="pcb-save")
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="pcb-reload")
run(["easyeda","doc","switch","--doc",PCB,"--window",WIN],timeout=300,tag="back-pcb")
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox"],timeout=300,tag="final")
i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); comps=d["result"]["components"]
print("total:",len(comps),flush=True)
for c in comps:
    if "_EXT" in (c.get("designator") or ""): print(c.get("designator"),"pid:",c.get("primitiveId"),"uid:",c.get("uniqueId"),flush=True)
print("RENAME-DONE",flush=True)
