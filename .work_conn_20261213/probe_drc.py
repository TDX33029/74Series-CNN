import subprocess,os,json
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
def run(args,timeout=300):
    p=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,env=env)
    return p.returncode,p.stdout,p.stderr
# test track: from J20001 pin45 pad (12061.1,-1573.7) west 600mil at y=-1573.7 (RESULT_VALID row), layer1, width6, net RESULT_VALID
# pin46 (RESULT_IN3) at (11961.1,-1573.7): track passes west along same row -> passes over pin46 pad? pin45 x12061 -> west passes x11961 = pin46 centertext: overlap expected. Instead test: track from pin45 south? Let's do two probes:
# P1: horizontal west from pin45 at y=-1573.7 len 400 (crosses pin46 column x11961 same y) -> should violate (over pad)
# P2: horizontal west from pin45 at y=-1625 (51 south) len 400 -> distance to pin46 center: dy=51.3 -> clearance 51.3-31.5-3=16.8 PASS expected; to pin47 (12061,-1473) dy=151 ok.
probes=[("P1-over-pad",12061.1,-1573.7,11661.1,-1573.7),("P2-51south",12061.1,-1625.0,11661.1,-1625.0)]
for name,x1,y1,x2,y2 in probes:
    rc,out,err=run(["easyeda","pcb","track","--x1",str(x1),"--y1",str(y1),"--x2",str(x2),"--y2",str(y2),"--layer","1","--width","6","--net","RESULT_VALID","--doc",PCB,"--window",WIN])
    print(name,"track rc",rc,out[:300].replace("\n"," "))
rc,out,err=run(["easyeda","pcb","drc","--doc",PCB,"--window",WIN],timeout=600)
d=json.loads(out); r=d.get("result") or d
print("DRC keys:",list(r.keys())[:10])
s=json.dumps(r,ensure_ascii=False)
print(s[:3500])
