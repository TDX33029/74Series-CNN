import json
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
POWER={"GND","+5V","+VLED"}
nets={}
for ds,info in live.items():
    for p in info["pads"]:
        net=p.get("net") or ""
        if not net or net in POWER: continue
        nets.setdefault(net,[]).append({"conn":ds,"pin":int(p["padNumber"]),"x":p["x"],"y":p["y"]})
json.dump(nets,open(r".work_conn_20261213/plan/signal_nets_new.json","w",encoding="utf-8"),ensure_ascii=False)
print("signal nets:",len(nets),"multi-pad:",sum(1 for v in nets.values() if len(v)>=2))
# update router modules' LIVE/NETS paths by writing fresh copies router9 (v5 grid + precise disc hybrid via PDISC soft)
