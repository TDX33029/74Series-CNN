import json,math,collections
d=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
nets=json.load(open(r".work_conn_20261213/plan/signal_nets.json",encoding="utf-8"))
# channel pitch calibration: use grid 315 mil (8mm) -> safer; choose 295? compute max tracks/channel need
# Count nets whose straight path must cross channel i (between conn i and i+1)
order=sorted(d.keys(), key=lambda k:-d[k]["center"]["x"])
chans=[]
for i in range(len(order)-1):
    a,b=order[i],order[i+1]
    cross=[]
    for net,ends in nets.items():
        cs=set(e["conn"] for e in ends)
        # path crosses channel if ends on both sides (simple span rule)
        ia=min(order.index(c) for c in cs); ib=max(order.index(c) for c in cs)
        if ia<=i<ib: cross.append(net)
    chans.append((a,b,len(cross)))
for a,b,n in chans: print(f"channel {a}|{b}: {n} nets cross")
mx=max(n for _,_,n in chans)
print("max crossing nets (span rule):",mx)
# effective track pitch with 0.254mm rules: track 10mil + clearance 10mil => 20mil; conservative 40mil => capacity per 315 channel ~7
print("315mil channel @40mil pitch capacity ~",315//40," @20mil ~",315//20)
# MST-based estimate: count edges in minimum spanning tree by index span
# Build union: for each net, connect consecutive-in-x pads
edges=[]
for net,ends in nets.items():
    if len(ends)<2: continue
    es=sorted(ends,key=lambda e:order.index(e["conn"]))
    for u,v in zip(es,es[1:]):
        edges.append((abs(order.index(u["conn"])-order.index(v["conn"])),net,u["conn"],v["conn"]))
print("MST-style consecutive edges:",len(edges), "max span:",max(e[0] for e in edges))
spanc=collections.Counter(e[0] for e in edges); print("span histogram:",dict(sorted(spanc.items())))
