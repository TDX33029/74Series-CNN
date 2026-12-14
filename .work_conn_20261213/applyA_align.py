import subprocess,os,json,time
WIN="fac2d29c-4127-4828-a493-5b40fa09322f"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=600,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0: print(" OUTtail:",(p.stdout or "")[-500:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
def live_list(tag):
    rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300,tag=tag)
    i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); return {c["designator"]:c for c in d["result"]["components"]}
new=json.load(open(r".work_conn_20261213/plan/subA_pads_layout.json",encoding="utf-8"))
rename=json.load(open(r".work_conn_20261213/plan/rename_map_live.json",encoding="utf-8"))
def centroid(pads):
    return sum(p["x"] for p in pads)/len(pads), sum(p["y"] for p in pads)/len(pads)
# 第1轮：逐连接器按焊盘质心纠偏（dx,dy 同时给）
for rnd in range(2):
    live=live_list(f"r{rnd}-list")
    todo=[]
    for code,info in new.items():
        if not code.startswith("J2"): continue
        page=rename[code]["page"]; c=live.get(page)
        if not c or not c.get("pads"): print("MISS",code,page,flush=True); continue
        tx,ty=centroid(info["pads"]); lx,ly=centroid(c["pads"])
        dx,dy=tx-lx,ty-ly
        if abs(dx)>0.6 or abs(dy)>0.6: todo.append((page,c["primitiveId"],dx,dy,lx,ly,tx,ty))
    print(f"round{rnd} todo={len(todo)}",flush=True)
    for page,pid,dx,dy,lx,ly,tx,ty in todo:
        # --center 需要绝对中心；用当前bbox中心+纠偏量，避免anchor口径差
        b=live[page].get("bbox") or {}
        bx=(b["minX"]+b["maxX"])/2; by=(b["minY"]+b["maxY"])/2
        rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--center","--x",str(bx+dx),"--y",str(by+dy),"--doc",PCB,"--window",WIN],timeout=300,tag=f"fix-{page}")
        print(f" {page} dx={dx:.2f} dy={dy:.2f} ok={rc==0 and chr(34)+'ok'+chr(34) in out}",flush=True)
    run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag=f"r{rnd}-save")
    run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag=f"r{rnd}-reload")
live=live_list("final-list")
bad=[]
for code,info in new.items():
    if not code.startswith("J2"): continue
    page=rename[code]["page"]; c=live.get(page)
    tx,ty=centroid(info["pads"]); lx,ly=centroid(c["pads"])
    e=max(abs(lx-tx),abs(ly-ty))
    if e>0.6: bad.append((page,round(lx-tx,2),round(ly-ty,2)))
print("FINAL bad(>0.6mil):",bad,flush=True)
json.dump({"bad":bad},open(r".work_conn_20261213/plan/applyA_align_verify.json","w",encoding="utf-8"))
print("ALIGN-DONE",flush=True)
