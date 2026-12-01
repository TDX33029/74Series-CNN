# -*- coding: utf-8 -*-
"""物理连通图：板内网 + 40 道接缝的 J3-J1 / J4-J2 逐脚边，做 union-find。
不使用 merged_joint_73.json 的全局同名网合并。
"""
import sys, json, collections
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
def cls(n):
    if n in RAIL: return 'power'
    if n.upper().startswith('SPARE'): return 'spare'
    return 'real'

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
boards={}
for mod,bs in GROUPS.items():
    for b in bs:
        c,nets=parse_protel2(netlist_path(mod,b))
        boards[b]=nets
        # 板内网：同一网的所有脚 union（局部连通）
        for net,pl in nets.items():
            pl=list(pl)
            if len(pl)<2: 
                for r,p in pl: uf.find('%s|%s.%s'%(b,r,p))
                continue
            first='%s|%s.%s'%(b,pl[0][0],pl[0][1])
            for r,p in pl[1:]:
                uf.union(first,'%s|%s.%s'%(b,r,p))

# 接缝边：上板 J3.pin == 下板 J1.pin ; 上板 J4.pin == 下板 J2.pin
seam_edges=0
for mod,bs in GROUPS.items():
    for i in range(len(bs)-1):
        up,lo=bs[i],bs[i+1]
        for (ua,la) in (('J3','J1'),('J4','J2')):
            for pin in range(1,61):
                a='%s|%s.%d'%(up,ua,pin)
                b='%s|%s.%d'%(lo,la,pin)
                if uf.find(a)!=a: pass
                uf.union(a,b); seam_edges+=1

def comp_size(node):
    r=uf.find(node)
    return sum(1 for k in uf.p if uf.find(k)==r)

# 找出 84 个分板单成员真实信号脚
single=[]
for mod,bs in GROUPS.items():
    for b in bs:
        for net,pl in boards[b].items():
            if cls(net)!='real': continue
            pl=list(pl)
            if len(pl)==1 and pl[0][0].startswith('J'):
                r,p=pl[0]
                single.append((mod,b,r,str(p),net))

print("=== 物理连通图验证 ===")
print("接缝边数:", seam_edges, "（应为 40 道 × 2 通道 × 60 脚 = 4800）")
print("分板单成员真实信号脚:", len(single))
sizes=[comp_size('%s|%s.%s'%(b,r,p)) for _,b,r,p,_ in single]
print("其物理分量大小: min=%d max=%d" % (min(sizes),max(sizes)))
print("分量为1（真孤立）:", sum(1 for s in sizes if s==1))

print("\n=== 关键样本 ===")
for target in [('B07A-1_POOL2','J4','11'),('B10A-1_ARGMAX','J3','44'),('B08A-12_FC1','J1','37')]:
    b,ref,pin=target
    node='%s|%s.%s'%(b,ref,pin)
    if node in uf.p:
        r=uf.find(node)
        members=sorted(k for k in uf.p if uf.find(k)==r)
        print("\n  %s 物理分量 = %d 脚" % (node,len(members)))
        for m in members: print("      ",m)
    else:
        print("  %s 不在图中"%node)

json.dump(dict(single=[[a,b,c,d,e] for a,b,c,d,e in single],
               sizes=sizes), open(r"D:/Document/tempPrj/74Series-CNN/Simulation3/.audit_probe/physical_conn.json","w"), ensure_ascii=False, indent=1)
