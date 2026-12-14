import subprocess,os,json,time
WIN="a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=600,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print(" OUTtail:",(p.stdout or "")[-700:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
SCH="34935b5642fc0c34"
LIB="0819f05c4eef4c71ace90d822a990e87"; DEV="3e4ee5c25edc40398db21a166f54374a"
ext=json.load(open(r"tools/split_rebuild_20261126/.work/auth/ext_headers.json",encoding="utf-8"))
def kind(net):
    if net=="GND": return "ground"
    if net in ("+5V","+VLED"): return "power"
    return "net_label"
jobs=[
 ("B05A_POOL1","J20401","B05_POOL1_EXT","new64-B05"),
 ("B06A_CONV2","J20501","B06_CONV2_EXT","new64-B06"),
 ("B07A_POOL2","J20601","B07_POOL2_EXT","new64-B07"),
 ("B08A_FC1","J20701","B08_FC1_EXT","new64-B08"),
 ("B09A_FC2","J20801","B09_FC2_EXT","new64-B09"),
 ("B10A_ARGMAX","J20901","B10_ARGMAX_EXT","new64-B10"),
]
res={}
for gname,des,pagename,uid in jobs:
    rc,out,err=run(["easyeda","sch","page-new","--schematic",SCH,"--window",WIN],timeout=300,tag=f"newpage-{pagename}")
    i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); r=d.get("result") or {}
    print(" newpage result keys:",list(r.keys())[:10],str(r)[:400].replace("\n"," "),flush=True)
    puuid=r.get("uuid") or r.get("pageUuid") or (r.get("page") or {}).get("uuid")
    if not puuid:
        # list pages to find newest
        rc2,out2,err2=run(["easyeda","sch","pages","--window",WIN],timeout=300,tag="pages")
        i2=out2.find('{'); d2,_=json.JSONDecoder().raw_decode(out2[i2:]); pages=(d2.get("result") or {}).get("pages") or []
        cand=[p for p in pages if p.get("name") not in ("POWER",) and not p.get("name","").startswith("B0") and not p.get("name","").startswith("B1")]
        print(" cand new pages:",cand,flush=True)
        puuid=cand[-1]["uuid"] if cand else None
    print(" page uuid:",puuid,flush=True)
    res[des]={"group":gname,"pagename":pagename,"pageUuid":puuid,"steps":[]}
    if puuid:
        # rename page
        rc3,out3,err3=run(["easyeda","sch","page-rename","--doc",puuid,"--name",pagename,"--window",WIN],timeout=300,tag=f"rename-{pagename}")
        print(" rename out:",out3[:400].replace("\n"," "),flush=True)
        res[des]["steps"].append(["rename",rc3])
        # place part on this page
        rc4,out4,err4=run(["easyeda","sch","place","--lib",LIB,"--uuid",DEV,"--x","200","--y","300","--designator",des,"--unique-id",uid,"--doc",puuid,"--window",WIN],timeout=600,tag=f"place-{des}")
        print(" place out:",out4[:400].replace("\n"," "),flush=True)
        res[des]["steps"].append(["place",rc4])
        run(["easyeda","sch","save","--doc",puuid,"--window",WIN],timeout=300,tag=f"save-{pagename}")
        # connect all pins
        h=[x for x in ext["headers"] if x["group"]==gname][0]; pins=h["pins"]
        okc=0; failc=[]
        for pn in sorted(pins.keys(), key=lambda s:int(s)):
            net=pins[pn]
            if not net: continue
            rc5,out5,err5=run(["easyeda","sch","connect","--pin",f"{des}:{pn}","--kind",kind(net),"--net",net,"--doc",puuid,"--window",WIN],timeout=300,tag=f"conn-{des}:{pn}")
            if rc5==0 and '"ok": true' in out5: okc+=1
            else: failc.append([pn,net])
        print(f"{des} connected {okc} fails {len(failc)} {failc[:5]}",flush=True)
        res[des]["connected"]=okc; res[des]["connFails"]=failc
        run(["easyeda","sch","save","--doc",puuid,"--window",WIN],timeout=300,tag=f"save2-{pagename}")
    json.dump(res,open(r".work_conn_20261213/plan/bak_new64_20261214/newpages_result.json","w",encoding="utf-8"),ensure_ascii=False)
print("NEWPAGES-DONE",flush=True)
