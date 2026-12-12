import re,collections
D='.work_route_20261205/bridge/netlists_fresh_20261211/'
for b in ['B05A_POOL1_b1','B05A_POOL1_b2','B05A_POOL1_b3','B05A_POOL1_b4',
          'B07A_POOL2_b1','B07A_POOL2_b2','B07A_POOL2_b3','B07A_POOL2_b4']:
    p=D+b+'.enet'
    t=open(p,encoding='utf-8',errors='ignore').read()
    i=t.find('\n(')
    refs=set(); nets=0
    for m in re.finditer(r'\n\(\s*\n?([^\s\(\)]+)\s*\n(.*?)\n\)',t[i:],re.S):
        nets+=1
        for ln in m.group(2).split('\n'):
            pr=ln.strip().split()
            if len(pr)>=2 and '-' in pr[0]: refs.add(pr[0].rsplit('-',1)[0])
    js=sorted(r for r in refs if re.match(r'^(J\d+|J2\d{4})$',r))
    devs=len(set(re.findall(r'\nDESIGNATOR\n(\S+)',t)))
    print('%-16s 器件%4d 网络%4d  连接器: %-30s'%(b,devs,nets,','.join(js) or '★无'))
