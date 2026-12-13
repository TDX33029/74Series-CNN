import json,collections
d=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
BOARD={"x0":0.0,"x1":12598.4252,"y0":-3937.0079,"y1":0.0}  # y0=min
POWER={"GND","+5V","+VLED"}
order=sorted(d.keys(), key=lambda k:-d[k]["center"]["x"])
# per-connector power pads (physical)
def ppads(ds):
    out=[]
    for p in d[ds]["pads"]:
        if p.get("net") in POWER:
            out.append((int(p["padNumber"]),p["net"],p["x"],p["y"]))
    return sorted(out)
print("=== power pads per connector (net counts) ===")
for ds in order:
    c=collections.Counter(n for _,n,_,_ in ppads(ds))
    print(ds, dict(c), "pins:", [(n,net) for n,net,_,_ in ppads(ds)][:14])
# distinct power-pin NUMBER sets
sets={}
for ds in order:
    s=frozenset((n,net) for n,net,_,_ in ppads(ds))
    sets.setdefault(s,[]).append(ds)
print("\n=== distinct power-pin layouts:",len(sets))
for s,ds in sets.items():
    print(len(ds),"connectors e.g.",ds[0],"layout:",sorted(s))
# signal net connectivity: pads per net across board (2-pad nets = between two connectors)
netpads=collections.defaultdict(list)
for ds in order:
    for p in d[ds]["pads"]:
        net=p.get("net")
        if net and net not in POWER:
            netpads[net].append((ds,int(p["padNumber"]),p["x"],p["y"]))
cnt=collections.Counter(len(v) for v in netpads.values())
print("\n=== signal nets by pad-count:",dict(sorted(cnt.items())))
print("total signal nets:",len(netpads))
# nets with >2 pads
multi={k:v for k,v in netpads.items() if len(v)>2}
print("multi-pad nets:",len(multi))
for k,v in list(multi.items())[:12]: print(" ",k,len(v),[(a,b) for a,b,_,_ in v][:6])
# single-pad nets (dangling on backplane: other end on submodule via connector? check)
single=[k for k,v in netpads.items() if len(v)==1]
print("single-pad signal nets:",len(single), single[:15])
# empty-net pads
empty=sum(1 for ds in order for p in d[ds]["pads"] if not p.get("net"))
print("empty-net pads total:",empty)
for ds in order:
    e=[int(p["padNumber"]) for p in d[ds]["pads"] if not p.get("net")]
    if e: print(ds,"empty pins:",e)
# save net list for routing
json.dump({k:[{"conn":a,"pin":b,"x":x,"y":y} for a,b,x,y in v] for k,v in netpads.items()},
          open(r".work_conn_20261213/plan/signal_nets.json","w",encoding="utf-8"),ensure_ascii=False)
print("saved signal_nets.json")
