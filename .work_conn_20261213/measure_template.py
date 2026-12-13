import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300)
d=json.loads(out); comps=d["result"]["components"]
data={c["designator"]:{k:c.get(k) for k in ("layer","rotation","center","bbox","primitiveId","pads")} for c in comps}
json.dump(data,open(r".work_conn_20261213/plan/pads_live6.json","w",encoding="utf-8"),ensure_ascii=False)
print("ncomp",len(comps))
for cap in ("C1","C2"):
    c=data[cap]
    print(cap,"L"+str(c["layer"]),"rot"+str(c["rotation"]),"ctr",[round(c["center"]["x"],1),round(c["center"]["y"],1)],"bbox",{k:round(v,1) for k,v in c["bbox"].items()})
    for p in c["pads"]:
        print("  pin",p["padNumber"],"net",p.get("net"),"xy",[round(p["x"],1),round(p["y"],1)],"relCtr",[round(p["x"]-c["center"]["x"],1),round(p["y"]-c["center"]["y"],1)])
j=data["J20001"]
print("J20001 ctr",[round(j["center"]["x"],1),round(j["center"]["y"],1)],"bbox",{k:round(v,1) for k,v in j["bbox"].items()})
pads={int(p["padNumber"]):p for p in j["pads"]}
for pin in (1,2,3,4,5,6,7,8,9,10,11):
    p=pads[pin]; print(" Jpin",pin,p.get("net"),[round(p["x"],1),round(p["y"],1)])
# template offsets: cap center rel to J center, and rel to its src pad
for cap,srcpin in (("C1",1),("C2",1)):
    c=data[cap]; cx,cy=c["center"]["x"],c["center"]["y"]
    print(cap,"relJctr dx",round(cx-j["center"]["x"],1),"dy",round(cy-j["center"]["y"],1))
