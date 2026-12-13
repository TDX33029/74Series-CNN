import subprocess,os,json,sys,time
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=120):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
CAPLIB="0819f05c4eef4c71ace90d822a990e87"; CAPDEV="83f9d86cb8d64ab5a1119bf51bfd15af"
# pages from recon json
rec=json.load(open(r".work_route_20261205/backplane_pcb_recon_20261213.json",encoding="utf-8"))
pages=rec["boards"][0]["pages"]  # name,uuid
if not pages: pages=rec["board2"]["pages"]
print("pages:",len(pages))
mode=sys.argv[1] if len(sys.argv)>1 else "pilot"
def caps_on(page):
    rc,out,err=run(["easyeda","sch","connectivity","--doc",page,"--window",WIN],timeout=180)
    if rc!=0: return None,out+err
    d=json.loads(out)
    comps=[c for c in d.get("components",[]) if c.get("ref","").startswith("C2")]
    # nets lookup
    netname={n["id"]:n["name"] for n in d.get("nets",[])}
    res=[]
    for c in comps:
        conns={}
        for cc in d.get("connections",[]):
            if cc.get("componentId")==c["id"]:
                conns[cc["pinNumber"]]=netname.get(cc["netId"],"??")
        res.append((c["ref"],conns))
    return sorted(res),None
if mode=="pilot":
    target=[p for p in pages if p["n"]=="B02_TIMING"][0]
    print("pilot page:",target)
    print("before:",caps_on(target["u"]))
    page=target["u"]
    for des,(x,y) in [("C21001",(495,395)),("C21002",(535,395))]:
        rc,out,err=run(["easyeda","sch","place","--lib",CAPLIB,"--uuid",CAPDEV,"--x",str(x),"--y",str(y),"--rotation","270","--designator",des,"--doc",page,"--window",WIN])
        print(des,"place rc",rc,out[:700])
    print("after place (no nets yet):",caps_on(page))
