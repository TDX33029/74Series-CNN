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
old=parse('Simulation3/sim_current/rtl_eda/cnn74_top_eda.v')
new=parse('Simulation4/rtl_eda/cnn74_top_eda.v')
o={tail(k):(k,v) for k,v in old.items() if k.startswith('B06')}
n={tail(k):(k,v) for k,v in new.items() if k.startswith('B06')}
print('only in OLD B06:')
for k in sorted(set(o)-set(n)):
    print('  ',o[k][0],o[k][1][0])
