import subprocess,os,json,time
WIN="a821d27e-1b69-4d4f-8f62-5f129820a946"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=900,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print((p.stdout or "")[-700:],(p.stderr or "")[-300:],flush=True)
    return p.returncode,p.stdout,p.stderr
def parse(out):
    i=out.find('{')
    if i<0: return None
    try:
        d,_=json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None
mapping=json.load(open(r".work_conn_20261213/plan/rename_map_live.json",encoding="utf-8"))
pcbJ=json.load(open(r".work_conn_20261213/plan/pcb_J_live.json",encoding="utf-8"))
pcbmap={c["designator"]:(c.get("primitiveId") or c.get("id")) for c in pcbJ}
print("mapping",len(mapping),"pcb",len(pcbmap),flush=True)
fails=[]
# per page: switch, modify sch, save, verify list
for old in sorted(mapping):
    pg=mapping[old]["page"]; pid=mapping[old]["primitiveId"]
    run(["easyeda","doc","switch",pg,"--window",WIN],timeout=300,tag=f"switch {pg}")
    rc,out,err=run(["easyeda","sch","modify","--id",pid,"--designator",pg,"--window",WIN],timeout=600,tag=f"sch-mod {old}->{pg}")
    d=parse(out); ok = rc==0 and d is not None and d.get("ok") is True
    print("  ok:",ok,flush=True)
    if not ok: fails.append(("sch",old,pg)); continue
    run(["easyeda","sch","save","--window",WIN],timeout=300,tag="sch-save")
    # verify this page
    rc2,out2,err2=run(["easyeda","sch","list","--page",pg,"--window",WIN],timeout=600,tag="sch-list")
    d2=parse(out2); comps=((d2 or {}).get("result") or {}).get("components") or []
    got=[c.get("designator") for c in comps if c.get("primitiveId")==pid]
    print("  verify:",got,flush=True)
    if got!=[pg]: fails.append(("sch-verify",old,pg,got))
print("SCH DONE fails:",fails,flush=True)
json.dump({"fails":fails},open(r".work_conn_20261213/plan/rename_sch_result.json","w",encoding="utf-8"),ensure_ascii=False)
## PCB side: switch to PCB, modify each by primitiveId
run(["easyeda","doc","switch",PCB,"--window",WIN],timeout=300,tag="switch-pcb")
pfails=[]
for old in sorted(mapping):
    pg=mapping[old]["page"]; pid=pcbmap.get(old)
    if not pid: pfails.append(("no-pcb-id",old)); continue
    rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--patch",json.dumps({"designator":pg}),"--doc",PCB,"--window",WIN],timeout=600,tag=f"pcb-mod {old}->{pg}")
    d=parse(out); ok = rc==0 and d is not None and d.get("ok") is True
    print("  ok:",ok,flush=True)
    if not ok: pfails.append(("pcb",old,pg))
run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag="pcb-save")
print("PCB DONE fails:",pfails,flush=True)
json.dump({"fails":fails,"pcb_fails":pfails},open(r".work_conn_20261213/plan/rename_all_result.json","w",encoding="utf-8"),ensure_ascii=False)
# final verify PCB list
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox"],timeout=600,tag="pcb-list-final")
d=parse(out); comps=((d or {}).get("result") or {}).get("components") or []
des=sorted(c.get("designator") for c in comps)
print("PCB designators:",des,flush=True)
json.dump(des,open(r".work_conn_20261213/plan/pcb_designators_after_rename.json","w",encoding="utf-8"),ensure_ascii=False)
