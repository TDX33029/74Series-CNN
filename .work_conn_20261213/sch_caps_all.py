import subprocess,os,json,sys,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
CAPLIB="0819f05c4eef4c71ace90d822a990e87"; CAPDEV="83f9d86cb8d64ab5a1119bf51bfd15af"
pages=json.load(open(r".work_route_20261205/backplane_pcb_recon_20261213.json",encoding="utf-8"))["board2"]["pages"]
def run(args,timeout=120):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
def caps(page):
    rc,out,err=run(["easyeda","sch","connectivity","--doc",page,"--window",WIN],timeout=180)
    d=json.loads(out); netname={n["id"]:n["name"] for n in d.get("nets",[])}
    res={}
    for c in d.get("components",[]):
        if c.get("ref","").startswith("C2"):
            res[c["ref"]]={cc["pinNumber"]:netname.get(cc["netId"]) for cc in d.get("connections",[]) if cc.get("componentId")==c["id"]}
    return res
# designator scheme: J20xxx -> C20xxx1(+5V),C20xxx2(+VLED); pilot B02 already done C21001/2 pattern keeps J-number mapping below
def des_for(page_name,conn_des):
    num=conn_des[1:]  # e.g. 20001
    return (f"C{num}1", f"C{num}2")
# conn per page: name -> J designator map from recon order + pads: derive from page names
PAGEMAP={"B01_SUPERVISOR":"J20001","B02_TIMING":"J20101",
"B03-1_MEMORY":"J20201","B03-2_MEMORY":"J20202","B03-3_MEMORY":"J20203","B03-4_MEMORY":"J20204",
"B03-5_MEMORY":"J20205","B03-6_MEMORY":"J20206","B03-7_MEMORY":"J20207","B03-8_MEMORY":"J20208",
"B04R_CONV1-1":"J20401","B04R_CONV1-2":"J20402","B04R_CONV1-3":"J20403","B04R_CONV1-4":"J20404",
"B04R_CONV1-5":"J20405","B04R_CONV1-6":"J20406","B04R_CONV1-7":"J20407","B04R_CONV1-8":"J20408",
"B04R_CONV1-9":"J20409","B04R_CONV1-10":"J20410","B04R_CONV1-11":"J20411",
"B11-1_BUSFAB":"J21001","B11-2_BUSFAB":"J21002",
"B12-1_HOSTIO":"J21101","B12-2_HOSTIO":"J21102","B12-3_HOSTIO":"J21103"}
results={}
for pg in pages:
    name=pg["n"]; uuid=pg["u"]; conn=PAGEMAP[name]
    d5,dv=des_for(name,conn)
    cur=caps(uuid)
    need5 = cur.get(d5)!={"1":"+5V","2":"GND"}
    needv = cur.get(dv)!={"1":"+VLED","2":"GND"}
    if not need5 and not needv:
        print(name,conn,"already OK",cur); results[name]="ok"; continue
    # pilot B02 used C21001/C21002 same scheme? J20101 -> C201011? check: des_for gives C201011/C201012 (7 chars) but pilot used C21001(6). Fix: use pilot names for B02.
    if name=="B02_TIMING":
        d5,dv="C21001","C21002"
        cur=caps(uuid); need5=cur.get(d5)!={"1":"+5V","2":"GND"}; needv=cur.get(dv)!={"1":"+VLED","2":"GND"}
        if not need5 and not needv:
            print(name,"pilot OK skip"); results[name]="ok"; continue
    print(name,conn,"need5",need5,"needv",needv,"cur",cur)
    if d5 not in cur:
        rc,out,err=run(["easyeda","sch","place","--lib",CAPLIB,"--uuid",CAPDEV,"--x","495","--y","395","--rotation","270","--designator",d5,"--doc",uuid,"--window",WIN])
        print(" place",d5,"rc",rc)
    if dv not in cur:
        rc,out,err=run(["easyeda","sch","place","--lib",CAPLIB,"--uuid",CAPDEV,"--x","535","--y","395","--rotation","270","--designator",dv,"--doc",uuid,"--window",WIN])
        print(" place",dv,"rc",rc)
    for pin,kind,net in [(f"{d5}:1","net_label","+5V"),(f"{d5}:2","gnd","GND"),(f"{dv}:1","net_label","+VLED"),(f"{dv}:2","gnd","GND")]:
        rc,out,err=run(["easyeda","sch","connect","--pin",pin,"--kind",kind,"--net",net,"--doc",uuid,"--window",WIN])
        print(" connect",pin,net,"rc",rc,"ok:",'"ok": true' in out)
    after=caps(uuid)
    ok = after.get(d5)=={"1":"+5V","2":"GND"} and after.get(dv)=={"1":"+VLED","2":"GND"}
    print(name,"VERIFY",ok,after); results[name]="PASS" if ok else "CHECK:"+str(after)
json.dump(results,open(r".work_conn_20261213/plan/sch_caps_results.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("SUMMARY:",results)
