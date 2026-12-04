#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在固定 B06-5 IC 落位的前提下，离线评估 LED 驱动组是否值得搬到 B09/B10。"""
import json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__))
import b06_partition as bp

ROOT = bp.ROOT
BUILD = bp.BUILD
BEST = os.path.join(bp.OUT, "b06_partition_best.json")

def main():
    B, S, c1, c2 = bp.load()
    src, units, net_dev = bp.build_units(B, S, c1, c2)
    units_by_id = {u["id"]: u for u in units}
    boards = B["boards"]; bno = {b["board"]: i+1 for i,b in enumerate(boards)}
    net_base = {}
    for b in boards:
        for n in b["nets"]:
            if n not in bp.POWER: net_base.setdefault(n,set()).add(bno[b["board"]])
    base = bp.baseline_seams(B)
    uid_of = {d:u["id"] for u in units for d in u["devs"]}
    net_units = collections.defaultdict(set)
    for n,ds in net_dev.items():
        for d in ds: net_units[n].add(uid_of[d])
    best = json.load(open(BEST,encoding="utf-8"))
    assign = best["assign"]
    def counts_for(a):
        counts=list(base)
        for n,us in net_units.items():
            bs=set(net_base.get(n,set()))
            for u in us: bs.add(int(a[u][1:]))
            for s in range(min(bs),max(bs)): counts[s-1]+=1
            for s in range(min(net_base.get(n,set()) or {0}), max(net_base.get(n,set()) or {0})):
                pass
        # subtract base contribution
        for n in net_units:
            bs=net_base.get(n,set())
            if len(bs)>1:
                for s in range(min(bs),max(bs)): counts[s-1]-=1
        return counts
    cur=counts_for(assign)
    print("base",base,"cur",cur,"add",[c-b for c,b in zip(cur,base)])
    drivers=[u["id"] for u in units if u["kind"]=="DRV"]
    def led_on(b):
        return sum(1 for u in units if assign[u["id"]]==b and u["led"])
    for u in drivers:
        for b in ["B07","B08","B09","B10"]:
            if assign[u]==b: continue
            if led_on(b)+units_by_id[u]["led"]>25: continue
            a=dict(assign); a[u]=b
            c=counts_for(a)
            add=sum(max(0,x-y) for x,y in zip(c,base))
            delta=add-sum(max(0,x-y) for x,y in zip(cur,base))
            print(u, "from",assign[u],"to",b,"add",add,"delta",delta,"led",led_on(b)+units_by_id[u]["led"])

if __name__ == "__main__":
    main()
