import subprocess,os,json,collections,time
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=900):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
def parse(out):
    i=out.find('{')
    if i<0: return None
    d,_=json.JSONDecoder().raw_decode(out[i:]); return d
# get live window from health file written by shell? re-fetch via health command output parse
rc,out,err=run(["easyeda","health"],timeout=300)
d=parse(out); ws=(((d or {}).get("found") or {}).get("raw") or {}).get("windows") or []
win=ws[0]["windowId"] if ws else None
print("window:",win,flush=True)
PCB="d37f0e53933ec064"
run(["easyeda","doc","switch",PCB,"--window",win],timeout=300)
for lay in (1,2,15,16,17,18):
    t0=time.time()
    rc,out,err=run(["easyeda","pcb","track-list","--precise","--layer",str(lay),"--doc",PCB,"--window",win],timeout=1200)
    d=parse(out); r=(d or {}).get("result") or {}
    tracks=r.get("tracks") or (r if isinstance(r,list) else [])
    wc=collections.Counter(str(t.get("width")) for t in tracks)
    print(f"layer {lay}: tracks={len(tracks)} widths={dict(wc)} t={time.time()-t0:.0f}s rc={rc}",flush=True)
    if tracks: print("  sample:",json.dumps(tracks[0],ensure_ascii=False)[:300],flush=True)
    json.dump(tracks,open(rf".work_conn_20261213/plan/board_tracks_L{lay}.json","w",encoding="utf-8"),ensure_ascii=False)
