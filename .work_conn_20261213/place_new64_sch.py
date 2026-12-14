import subprocess,os,json,time
WIN="fac2d29c-4127-4828-a493-5b40fa09322f"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=600,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print(" OUTtail:",(p.stdout or "")[-700:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
# 原理图页：第一张可用页 B01？新件是互联地板对外口，放 B02_TIMING 页空白区（任一页均可同步到同一PCB2）
# 按板放置：每组64p放一张页，避免同页6件拥挤：B05->B01, B06->B02, B07->B11-1, B08->B12-1, B09->B03-1, B10->B04R-1
LIB="0819f05c4eef4c71ace90d822a990e87"; DEV="3e4ee5c25edc40398db21a166f54374a"
jobs=[
 ("B01_SUPERVISOR","J20401","B05"),
 ("B02_TIMING","J20501","B06"),
 ("B11-1_BUSFAB","J20601","B07"),
 ("B12-1_HOSTIO","J20701","B08"),
 ("B03-1_MEMORY","J20801","B09"),
 ("B04R_CONV1-1","J20901","B10"),
]
res={}
for page,des,tag in jobs:
    rc,out,err=run(["easyeda","sch","place","--lib",LIB,"--uuid",DEV,"--x","200","--y","300","--designator",des,"--unique-id",f"new64-{tag}","--doc",page,"--window",WIN],timeout=600,tag=f"place-{des}@{page}")
    print(out[:600].replace("\n"," "),flush=True)
    res[des]={"page":page,"rc":rc,"out":out[-800:]}
    # save page
    run(["easyeda","sch","save","--doc",page,"--window",WIN],timeout=300,tag=f"sch-save-{page}")
json.dump(res,open(r".work_conn_20261213/plan/bak_new64_20261214/sch_place_result.json","w",encoding="utf-8"),ensure_ascii=False)
print("SCH-PLACE-DONE",flush=True)
# read back each page to get uniqueIds + pin nets (should all be floating initially)
for page,des,tag in jobs:
    rc,out,err=run(["easyeda","sch","read","--page",page,"--window",WIN],timeout=600,tag=f"read-{page}")
    json.dump({"rc":rc,"out":out},open(rf".work_conn_20261213/plan/bak_new64_20261214/sch_read_{des}.json","w",encoding="utf-8"))
    print(des,"read rc",rc,"len",len(out),flush=True)
print("READ-DONE",flush=True)
