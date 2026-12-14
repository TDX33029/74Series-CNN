import subprocess,os,json,time
WIN="a1e2f6c1-dcae-48a0-af03-8066f1a7445e"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=900,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print(" OUTtail:",(p.stdout or "")[-600:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
LIB="0819f05c4eef4c71ace90d822a990e87"; DEV="3e4ee5c25edc40398db21a166f54374a"
ext=json.load(open(r"tools/split_rebuild_20261126/.work/auth/ext_headers.json",encoding="utf-8"))
res=json.load(open(r".work_conn_20261213/plan/bak_new64_20261214/newpages_result.json",encoding="utf-8"))
# rename pages correctly: --page <uuid> --name ...
for des,v in res.items():
    rc,out,err=run(["easyeda","sch","page-rename","--page",v["pageUuid"],"--name",v["pagename"],"--window",WIN],timeout=300,tag=f"rename-{v['pagename']}")
    print(" ",out[:300].replace("\n"," "),flush=True)
# verify pages list
rc,out,err=run(["easyeda","sch","pages","--window",WIN],timeout=300,tag="pages-after-rename")
i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); pages=(d.get("result") or {}).get("pages") or []
print("pages total:",len(pages),flush=True)
for p in pages:
    if "_EXT" in (p.get("name") or ""): print(" EXT page:",p,flush=True)
json.dump(pages,open(r".work_conn_20261213/plan/bak_new64_20261214/pages_after_rename.json","w",encoding="utf-8"))
# add to PCB at top-left slots (centers), rot0 horizontal. nets from ext pins.
slots={"J20401":(1750,-180),"J20501":(5050,-180),"J20601":(8350,-180),"J20701":(1750,-460),"J20801":(5050,-460),"J20901":(8350,-460)}
uidmap={"J20401":"new64-B05","J20501":"new64-B06","J20601":"new64-B07","J20701":"new64-B08","J20801":"new64-B09","J20901":"new64-B10"}
gres={des:v["group"] for des,v in res.items()}
outres={}
for des,(x,y) in slots.items():
    g=gres[des]
    h=[t for t in ext["headers"] if t["group"]==g][0]
    nets={k:v for k,v in h["pins"].items() if v}
    netsj=json.dumps(nets,ensure_ascii=False)
    rc,out,err=run(["easyeda","pcb","add-component","--library",LIB,"--uuid",DEV,"--x",str(x),"--y",str(y),"--rotation","0","--layer","1","--designator",des,"--unique-id",uidmap[des],"--nets",netsj,"--doc",PCB,"--window",WIN],timeout=900,tag=f"add-{des}")
    print(out[:500].replace("\n"," "),flush=True)
    outres[des]={"rc":rc,"out":out[-800:]}
    json.dump(outres,open(r".work_conn_20261213/plan/bak_new64_20261214/pcb_add_result.json","w",encoding="utf-8"))
    run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag=f"save-{des}")
print("PCB-ADD-DONE",flush=True)
run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag="reload")
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox"],timeout=300,tag="final-list")
i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); comps=d["result"]["components"]
print("total comps:",len(comps),flush=True)
for c in comps:
    if (c.get("designator") or "").startswith("J20"):
        b=c.get("bbox") or {}
        print(c.get("designator"),"layer:",c.get("layer"),"rot:",c.get("rotation"),"bbox:",[round(b.get(k,0),1) for k in ("minX","minY","maxX","maxY")],flush=True)
json.dump(comps,open(r".work_conn_20261213/plan/bak_new64_20261214/pcb_after_new64.json","w",encoding="utf-8"))
print("ALL-DONE",flush=True)
