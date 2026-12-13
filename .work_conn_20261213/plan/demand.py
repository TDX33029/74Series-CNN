import json,collections
d=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
nets=json.load(open(r".work_conn_20261213/plan/signal_nets.json",encoding="utf-8"))
order=sorted(d.keys(), key=lambda k:-d[k]["center"]["x"])
idx={c:i for i,c in enumerate(order)}
edges=[]
for net,ends in nets.items():
    if len(ends)<2: continue
    es=sorted(ends,key=lambda e:idx[e["conn"]])
    for u,v in zip(es,es[1:]):
        edges.append((net,u,v))
print("edges:",len(edges))
# per-channel crossings (edge spans channel i if idx[u]<=i<idx[v])
worst=[]
for i in range(len(order)-1):
    c=sum(1 for _,u,v in edges if idx[u["conn"]]<=i<idx[v["conn"]])
    worst.append(c)
    print(f"ch {order[i]}|{order[i+1]}: {c} tracks must cross")
print("max:",max(worst),"mean:",round(sum(worst)/len(worst),1))
print("capacity/ch 6 layers @20mil pitch(309 gap):",6*15," @30mil:",6*10," 3 layers @20:",3*15)
# long nets crossing whole board
long=[]
for net,ends in nets.items():
    if len(ends)<2: continue
    if max(idx[e["conn"]] for e in ends)-min(idx[e["conn"]] for e in ends)>=10:
        long.append((net,len(ends),min(idx[e["conn"]] for e in ends),max(idx[e["conn"]] for e in ends)))
print("board-spanning nets (span>=10):",len(long))
for t in sorted(long,key=lambda t:-t[3]+t[2])[:15]: print(" ",t)
