import re,glob,os,collections
D='.work_route_20261205/bridge/netlists_fresh_20261211'
for p in sorted(glob.glob(os.path.join(D,'*.enet'))):
    b=os.path.basename(p)[:-5]
    t=open(p,encoding='utf-8',errors='ignore').read()
    i=t.find('\n(\n'); i=t.find('\n(') if i<0 else i
    refs=set()
    for m in re.finditer(r'\n\(\s*\n?([^\s\(\)]+)\s*\n(.*?)\n\)',t[i:],re.S):
        for ln in m.group(2).split('\n'):
            pr=ln.strip().split()
            if len(pr)>=2 and '-' in pr[0]:
                refs.add(pr[0].rsplit('-',1)[0])
    js=sorted(r for r in refs if re.match(r'^(J\d+|J2\d{4})$',r))
    if not js:
        # 这块板的器件里有没有连接器 footprint
        fp=re.findall(r'HDR-[A-Z]+_\d+P[^\s]*',t)
        print('%-24s 网络里的J器件: (无)   文件内HDR封装: %s'%(b,sorted(set(fp)) or '无'))
