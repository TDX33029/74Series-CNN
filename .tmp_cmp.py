import re
def parse(p):
    txt=open(p,encoding='utf-8',errors='replace').read()
    d={}
    for m in re.finditer(r'^\s*(m_\w+)\s+(?:#\([^)]*\)\s*)?([A-Za-z_]\w*)\s*\((.*?)\);\s*$', txt, re.M):
        pins={}
        for pm in re.finditer(r'\.(p\d+)\(([^()]*)\)', m.group(3)):
            pins[pm.group(1)]=pm.group(2).strip()
        d[m.group(2)]=(m.group(1),pins)
    return d
def tail(i):
    m=re.search(r'U(\d+)$', i)
    return 'U'+m.group(1) if m else i
def blk(i):
    m=re.match(r'^(B\d+)', i)
    return m.group(1) if m else '?'
old=parse('Simulation3/sim_current/rtl_eda/cnn74_top_eda.v')
new=parse('Simulation4/rtl_eda/cnn74_top_eda.v')
print('total old',len(old),'new',len(new))
for bb in ['B01','B02','B03','B04','B05','B06','B07','B08','B09','B10','B11','B12']:
    o={tail(k):v for k,v in old.items() if blk(k)==bb}
    n={tail(k):v for k,v in new.items() if blk(k)==bb}
    md=[k for k in set(o)&set(n) if o[k][0]!=n[k][0]]
    nd=0
    for k in set(o)&set(n):
        for p in set(o[k][1])|set(n[k][1]):
            if o[k][1].get(p)!=n[k][1].get(p): nd+=1
    print('%s old=%3d new=%3d both=%3d modeldiff=%2d netdiff=%3d onlynew=%2d onlyold=%2d'
          % (bb,len(o),len(n),len(set(o)&set(n)),len(md),nd,len(set(n)-set(o)),len(set(o)-set(n))))
    for k in md[:6]: print('    MODEL',k,o[k][0],'->',n[k][0])
