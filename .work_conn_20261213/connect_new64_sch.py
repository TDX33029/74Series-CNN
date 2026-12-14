import subprocess,os,json,time
WIN="fac2d29c-4127-4828-a493-5b40fa09322f"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=900,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print(" OUTtail:",(p.stdout or "")[-600:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
ext=json.load(open(r"tools/split_rebuild_20261126/.work/auth/ext_headers.json",encoding="utf-8"))
PWR={"GND","+5V","+VLED"}
def kind(net):
    if net=="GND": return "ground"
    if net in ("+5V","+VLED"): return "power"
    return "net_label"
jobs=[
 ("B05A_POOL1","J20401","B01_SUPERVISOR","new64-B05"),
 ("B06A_CONV2","J20501","B02_TIMING","new64-B06"),
 ("B07A_POOL2","J20601","B11-1_BUSFAB","new64-B07"),
 ("B08A_FC1","J20701","B12-1_HOSTIO","new64-B08"),
 ("B09A_FC2","J20801","B03-1_MEMORY","new64-B09"),
 ("B10A_ARGMAX","J20901","B04R_CONV1-1","new64-B10"),
]
res={}
for gname,des,page,uid in jobs:
    h=[x for x in ext["headers"] if x["group"]==gname][0]
    pins=h["pins"]
    # switch to page first
    run(["easyeda","doc","switch","--doc",page,"--window",WIN],timeout=300,tag=f"switch-{page}")
    okc=0; failc=[]
    for pn in sorted(pins.keys(), key=lambda s:int(s)):
        net=pins[pn]
        if not net: continue
        rc,out,err=run(["easyeda","sch","connect","--pin",f"{des}:{pn}","--kind",kind(net),"--net",net,"--doc",page,"--window",WIN],timeout=300,tag=f"conn-{des}:{pn}->{net}")
        if rc==0 and '"ok": true' in out: okc+=1
        else: failc.append((pn,net,(out or "")[-300:]))
    print(f"{des} connected {okc} fails {len(failc)}",flush=True)
    run(["easyeda","sch","save","--doc",page,"--window",WIN],timeout=300,tag=f"save-{page}")
    res[des]={"ok":okc,"fails":failc}
    json.dump(res,open(r".work_conn_20261213/plan/bak_new64_20261214/sch_connect_result.json","w",encoding="utf-8"),ensure_ascii=False)
print("SCH-CONNECT-DONE",flush=True)
