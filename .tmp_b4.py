import re,collections
p='.work_route_20261205/bridge/netlists_fresh_20261211/B05A_POOL1_b4.enet'
t=open(p,encoding='utf-8',errors='ignore').read()
i=t.find('\n('); i=t.find('\n(\n') if t.find('\n(\n')>=0 else i
nets={}
for m in re.finditer(r'\n\(\s*\n?([^\s\(\)]+)\s*\n(.*?)\n\)',t[i:],re.S):
    pins=[]
    for ln in m.group(2).split('\n'):
        pr=ln.strip().split()
        if len(pr)>=2 and '-' in pr[0]: pins.append(pr[0])
    nets[m.group(1).strip()]=set(pins)
print('网络数',len(nets))
# 哪些网是单点（孤立）
single=[(n,list(p)) for n,p in nets.items() if len(p)==1]
print('单点网',len(single))
for n,pins in single[:15]: print('   ',n,pins)
print()
# 有名字的（非 AUTO_/$ ) 网
named=[n for n in nets if not n.startswith(('AUTO_','$','Net'))]
print('有意义的网名 %d 个:'%len(named))
for n in sorted(named)[:40]:
    print('   %-30s %d 脚'%(n,len(nets[n])))
