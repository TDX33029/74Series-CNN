import subprocess,os,json,time,sys,shutil
WIN="fac2d29c-4127-4828-a493-5b40fa09322f"; PCB="d37f0e53933ec064"; PROJ="5218875c427a46369f7d4bcb0aa34f82"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=600,tag=""):
    t0=time.time()
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    print(tag,"rc",p.returncode,f"t={time.time()-t0:.0f}s",flush=True)
    if p.returncode!=0:
        print(" OUTtail:",(p.stdout or "")[-600:].replace("\n"," "),flush=True)
        print(" ERR:",(p.stderr or "")[-300:].replace("\n"," "),flush=True)
    return p.returncode,p.stdout,p.stderr
def save_reload(tag):
    run(["easyeda","pcb","save","--doc",PCB,"--window",WIN],timeout=300,tag=tag+"-save")
    run(["easyeda","doc","reload","--doc",PCB,"--window",WIN],timeout=600,tag=tag+"-reload")
# 1) backup current live layout+copper counts before any mutation
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300,tag="pre-list")
i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); comps=d["result"]["components"]
live={c["designator"]:c for c in comps}
json.dump(live,open(r".work_conn_20261213/plan/live_before_A_apply.json","w",encoding="utf-8"),ensure_ascii=False)
print("pre comps:",len(comps),flush=True)
# 2) rip-up all tracks+vias (keep components/outline), then save+reload (K52)
run(["easyeda","pcb","rip-up","--doc",PCB,"--window",WIN],timeout=900,tag="rip-up")
save_reload("after-rip")
rc,out,err=run(["easyeda","pcb","track-list","--doc",PCB,"--window",WIN],timeout=300,tag="track-after-rip")
print("after rip track-list head:",out[:300].replace("\n"," "),flush=True)
# 3) move every block (connector + its 2 caps) by dx only, y unchanged, both X+Y set.
#    Targets from subA_pads_layout.json pad centroids; caps have no rotation change (rotation==0 already).
new=json.load(open(r".work_conn_20261213/plan/subA_pads_layout.json",encoding="utf-8"))
def ctr(info):
    xs=[p["x"] for p in info["pads"]]; ys=[p["y"] for p in info["pads"]]
    return sum(xs)/len(xs), sum(ys)/len(ys)
# map: new-layout key (old J/C designator) -> live designator (page name for connectors, same for caps)
rename=json.load(open(r".work_conn_20261213/plan/rename_map_live.json",encoding="utf-8"))
fails=[]
done=0
for ds in sorted(new.keys()):
    live_ds = rename[ds]["page"] if ds in rename else ds
    c=live.get(live_ds)
    if not c:
        print("MISS live:",ds,live_ds,flush=True); fails.append((ds,"miss")); continue
    tx,ty=ctr(new[ds])
    # live center from bbox centroid to avoid anchor offset trap; use c center if present else bbox center
    if c.get("center"):
        lx,ly=c["center"]["x"],c["center"]["y"]
    else:
        b=c["bbox"]; lx,ly=(b["minX"]+b["maxX"])/2,(b["minY"]+b["maxY"])/2
    if abs(tx-lx)<0.6 and abs(ty-ly)<0.6:
        done+=1; continue
    pid=c["primitiveId"]
    rc,out,err=run(["easyeda","pcb","modify","--id",pid,"--center","--x",str(tx),"--y",str(ty),"--doc",PCB,"--window",WIN],timeout=300,tag=f"move-{live_ds}")
    ok = rc==0 and '"ok": true' in out
    print(" ",live_ds,f"({lx:.1f},{ly:.1f})->({tx:.1f},{ty:.1f}) ok={ok}",flush=True)
    if not ok: fails.append((live_ds,out[-400:]))
    else: done+=1
print(f"MOVE done={done} fails={len(fails)}",flush=True)
for f in fails: print(" FAIL",f[0],str(f[1])[:300].replace("\n"," "),flush=True)
json.dump({"fails":fails,"done":done},open(r".work_conn_20261213/plan/applyA_move_result.json","w",encoding="utf-8"),ensure_ascii=False)
save_reload("after-move")
# 4) verify live vs new layout (bbox centers, tol 2mil; connectors pad-centroid check separately)
rc,out,err=run(["easyeda","pcb","list","--doc",PCB,"--window",WIN,"--include-bbox","--include-pads"],timeout=300,tag="post-list")
i=out.find('{'); d,_=json.JSONDecoder().raw_decode(out[i:]); comps=d["result"]["components"]
bad=[]
for c in comps:
    ds=c["designator"]
    # find new key: reverse rename for connectors
    nkey=None
    for k,v in rename.items():
        if v["page"]==ds: nkey=k; break
    if nkey is None: nkey=ds
    if nkey not in new: bad.append((ds,"no-target")); continue
    tx,ty=ctr(new[nkey])
    b=c.get("bbox")
    if not b or b.get("maxX") is None: bad.append((ds,"no-bbox")); continue
    bx,by=(b["minX"]+b["maxX"])/2,(b["minY"]+b["maxY"])/2
    # bbox center may offset from pad centroid for connectors; compare pad centroid if pads present
    pads=c.get("pads") or []
    if pads:
        px=sum(p["x"] for p in pads)/len(pads); py=sum(p["y"] for p in pads)/len(pads)
        errv=max(abs(px-tx),abs(py-ty))
    else:
        errv=max(abs(bx-tx),abs(by-ty))
    if errv>2.0: bad.append((ds,round(errv,2),round(px-tx,2) if pads else None,round(py-ty,2) if pads else None))
print("VERIFY bad:",bad,flush=True)
json.dump({"bad":bad},open(r".work_conn_20261213/plan/applyA_verify.json","w",encoding="utf-8"),ensure_ascii=False)
print("MOVE-PHASE-DONE",flush=True)
