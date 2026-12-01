# -*- coding: utf-8 -*-
"""检查：物理连通图里是否存在「同名网被拆成多个分量」= 真实开路。"""
import sys, collections
sys.path.insert(0, r"D:/Document/tempPrj/74Series-CNN/Simulation3")
from merge_export import parse_protel2, netlist_path

GROUPS = {
 'B05': ['B05A-%d_POOL1'%i for i in range(1,5)],
 'B06': ['B06A-%d_CONV2'%i for i in range(1,11)],
 'B07': ['B07A-%d_POOL2'%i for i in range(1,5)],
 'B08': ['B08A-%d_FC1'%i for i in range(1,13)],
 'B09': ['B09A-%d_FC2'%i for i in range(1,13)],
 'B10': ['B10A-%d_ARGMAX'%i for i in range(1,5)],
}
RAIL = {'GND','+5V','+VLED'}
class UF:
    def __init__(self): self.p={}
    def find(self,x):
        self.p.setdefault(x,x)
        while self.p[x]!=x:
            self.p[x]=self.p[self.p[x]]; x=self.p[x]
        return x
    def union(self,a,b):
        ra,rb=self.find(a),self.find(b)
        if ra!=rb: self.p[ra]=rb

uf=UF()
# 记录：每个「报文网名」-> 该网在各板上的节点
name_nodes=collections.defaultdict(list)
for mod,bs in GROUPS.items():
    for b in bs:
        c,nets=parse_protel2(netlist_path(mod,b))
        for net,pl in nets.items():
            pl=list(pl)
            for r,p in pl:
                node='%s|%s.%s'%(b,r,p)
                uf.find(node)
                name_nodes[net].append(node)
            if len(pl)>=2:
                f='%s|%s.%s'%(b,pl[0][0],pl[0][1])
                for r,p in pl[1:]:
                    uf.union(f,'%s|%s.%s'%(b,r,p))
# 接缝边
for mod,bs in GROUPS.items():
    for i in range(len(bs)-1):
        up,lo=bs[i],bs[i+1]
        for ua,la in (('J3','J1'),('J4','J2')):
            for pin in range(1,61):
                uf.union('%s|%s.%d'%(up,ua,pin), '%s|%s.%d'%(lo,la,pin))

print("=== 同名网在多板出现时，是否被接缝连通（按分量数）===")
split=[]
for name,nodes in name_nodes.items():
    if name in RAIL: continue
    if name.upper().startswith('SPARE'): continue
    boards_seen={n.split('|')[0] for n in nodes}
    if len(boards_seen)<2: continue
    comps={uf.find(n) for n in nodes}
    if len(comps)>1:
        # 只报告：该网在多个板上出现、却被拆成多个物理分量
        split.append((name, len(boards_seen), len(comps), len(nodes)))

print("跨板同名网总数:", sum(1 for n in name_nodes if len({x.split('|')[0] for x in name_nodes[n]})>=2 and n not in RAIL and not n.upper().startswith('SPARE')))
print("其中被拆成 >1 个物理分量的:", len(split))
if split:
    print("\n  网名 | 出现板数 | 物理分量数 | 总脚数")
    for s in sorted(split, key=lambda x:-x[2])[:30]:
        print("  %-40s %3d %5d %5d" % s[:4])
