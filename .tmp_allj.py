import re,glob,os,collections
D='.work_route_20261205/bridge/netlists_fresh_20261211'
def info(p):
    t=open(p,encoding='utf-8',errors='ignore').read()
    i=t.find('\n('); 
    refs=set(); nets=0; singles=[]
    for m in re.finditer(r'\n\(\s*\n?([^\s\(\)]+)\s*\n(.*?)\n\)',t[i:],re.S):
        nets+=1
        pins=[]
        for ln in m.group(2).split('\n'):
            pr=ln.strip().split()
            if len(pr)>=2 and '-' in pr[0]: pins.append(pr[0])
        refs|= {x.rsplit('-',1)[0] for x in pins}
        if len(pins)==1: singles.append((m.group(1).strip(),pins[0]))
    js={r for r in refs if re.match(r'^(J\d+|J2\d{4})$',r)}
    devs=len(set(re.findall(r'\nDESIGNATOR\n(\S+)',t)))
    return devs,nets,js,singles
rows=[]
for p in sorted(glob.glob(os.path.join(D,'*.enet'))):
    b=os.path.basename(p)[:-5]
    d,n,js,s=info(p)
    rows.append((b,d,n,js,len(s)))
print('%-24s %5s %5s %-30s %6s'%('板','器件','网络','连接器','单点网'))
for b,d,n,js,s in rows:
    mark=''
    if not js: mark='  ★★★ 无任何连接器'
    print('%-24s %5d %5d %-30s %6d%s'%(b,d,n,','.join(sorted(js)) or '-',s,mark))
