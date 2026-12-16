import re, glob, os, collections

D='.work_route_20261205/bridge/netlists_final_20261211'
def parse_enet(path):
    s=open(path,encoding='utf-8',errors='replace').read()
    comps={}
    for m in re.finditer(r'(?ms)^\[(.*?)^\]', s):
        blk=m.group(1).splitlines(); des=pt=None
        for i,l in enumerate(blk):
            l=l.strip()
            if l=='DESIGNATOR' and i+1<len(blk): des=blk[i+1].strip()
            if l=='PARTTYPE' and i+1<len(blk): pt=blk[i+1].strip()
        if des: comps[des]=pt
    nets={}
    for m in re.finditer(r'(?ms)^\(\r?\n(.*?)^\)', s):
        lines=m.group(1).splitlines(); name=lines[0].strip(); mem=[]
        for l in lines[1:]:
            parts=l.strip().split()
            if not parts or '-' not in parts[0]: continue
            p=parts[0]; tok=parts[1] if len(parts)>1 else ''
            des,pnum=p.split('-',1)
            pt=comps.get(des,''); pn=''
            if pt and tok.startswith(pt+'-'): pn=tok[len(pt)+1:]
            mem.append((des,pnum,pn,pt))
        nets[name]=mem
    return comps,nets

boards={os.path.basename(f)[:-5]:parse_enet(f) for f in sorted(glob.glob(D+'/*.enet'))}
net_boards=collections.defaultdict(set)
for b,(c,n) in boards.items():
    for net in n: net_boards[net].add(b)

# merge: non-$ nets with same name across boards -> global; $ nets local
def key_for(board,net):
    if net.startswith('$') or net.startswith('AUTO_') or net.startswith('/'):
        return (board,net)
    if len(net_boards[net]) <= 1:
        return (board,net)
    return ('GLOBAL',net)

universe=collections.defaultdict(list)
for b,(c,n) in boards.items():
    for net,mem in n.items():
        for m in mem: universe[key_for(b,net)].append((b,)+m)

# Check names that appear across multiple boards - sanity, and detect bare-name collisions
bare_multi=sorted([n for n,bs in net_boards.items() if len(bs)>1 and '/' not in n and not n.startswith('$')])
print('multi-board net names:',len(bare_multi))
print('bare-looking (no /):', [n for n in bare_multi if not n.startswith('G::')][:200])

# check for G:: prefixed? not in .enet
# Check any '/' name appearing in more than one module? fine.

RAILS={'GND','+5V','+VLED'}

def is_out(pt,pn):
    if pt in ('CD74HCT574EE4','SN74HCT574N','SN74HC574N'): return re.fullmatch(r'Q[0-7]',pn) is not None
    if pt in ('SN74HCT273N','SN74HC273N'): return re.fullmatch(r'[1-8]Q',pn) is not None
    if pt in ('SN74HCT541N','SN74HC541'): return re.fullmatch(r'Y[1-8]',pn) is not None
    if pt in ('CD74HC245E','SN74HC245N','SN74HCT245N3'): return re.fullmatch(r'[AB][1-8]',pn) is not None
    if pt in ('SN74HC00N','SN74HC02N','SN74HC04N','SN74HC08N','SN74HC32AN','SN74HC86N'): return re.fullmatch(r'[1-6]Y',pn) is not None
    if pt=='SN74HC157N': return re.fullmatch(r'[1-4]Y',pn) is not None
    if pt in ('CD74HC283E','SN74HC283N'): return re.fullmatch(r'S[0-3]',pn) is not None or pn=='COUT'
    if pt=='CD74HC74E': return pn in ('1Q','1Q#','2Q','2Q#')
    if pt=='SN74HC161N': return re.fullmatch(r'Q[A-D]|RCO',pn) is not None
    if pt=='SN74HC688N': return pn=='(P=Q)#'
    if pt in ('74HC138N','SN74HC138N','CD74HC238E','SN74HC238N'): return re.fullmatch(r'Y[0-7]',pn) is not None
    if pt=='SN74HC148N': return pn in ('A0','A1','A2','GS','EO')
    if pt in ('CD74HC85E','SN74HC85N'): return pn in ('(A>B)OUT','(A<B)OUT','(A=B)OUT')
    if pt in ('AS6C6264-55PCN','AS6C62256-55PCN'): return re.fullmatch(r'DQ[0-7]',pn) is not None
    if pt in ('AT27C512R-70PU','W27C512-45Z','AT28C256-15PU'): return re.fullmatch(r'O[0-7]',pn) is not None
    if pt.startswith('S8050'): return pn in ('C','3')
    return False

def is_in(pt,pn):
    if pt=='CD74HCT574EE4': return pn in ({'CP','OE#'}|{f'D{i}' for i in range(8)})
    if pt=='SN74HCT273N': return pn in ({'CLK','CLR#'}|{f'{i}D' for i in range(1,9)})
    if pt=='SN74HCT541N': return pn in ({'OE1','OE2'}|{f'A{i}' for i in range(1,9)})
    if pt=='SN74HCT245N3': return pn in ({'DIR','#OE'}|{f'A{i}' for i in range(1,9)}|{f'B{i}' for i in range(1,9)})
    return False

def cls(b,des,pn,pt):
    if des.startswith('J'): return 'CONN:'+b+':'+des
    if des.startswith('R') or pt=='Res_0402' or pt.startswith('0402'): return 'RES'
    if pn in RAILS or pt in RAILS: return 'RAIL'
    if is_out(pt,pn): return 'DRV:'+pt
    if pt.startswith('S8050'): return 'Q'
    if des.startswith('D') or pt=='HLMP-S301': return 'LED'
    if des.startswith('X') or pt=='ACH-8.000MHZ-EK': return 'OSC'
    if des.startswith('SW'): return 'SW'
    if is_in(pt,pn): return 'INONLY:'+pt
    return 'OTHER:'+pt

for t in ['CD74HCT574EE4','SN74HCT273N','SN74HCT541N','SN74HCT245N3']:
    print('\n'+'='*100); print('###',t)
    rows=[]
    for key,mem in universe.items():
        for m in mem:
            b,des,pnum,pn,pt=m
            if pt!=t or not is_in(pt,pn): continue
            others=[x for x in mem if not (x[0]==b and x[1]==des and x[2]==pnum)]
            rows.append((b,des,pnum,pn,key[1],others))
    agg=collections.Counter(); nets_by_cat=collections.defaultdict(set); ex_by_cat=collections.defaultdict(list)
    for b,des,pnum,pn,net,others in rows:
        classes=[cls(x[0],x[1],x[3],x[4]) for x in others]
        drvs=sorted(set(c[4:] for c in classes if c.startswith('DRV:')))
        conns=sorted(set(c[5:] for c in classes if c.startswith('CONN:')))
        inonly=sorted(set(c[7:] for c in classes if c.startswith('INONLY:')))
        # build signature excluding rail/res/conn detail
        sig=[]
        if drvs: sig+=drvs
        if conns: sig.append('CONN')
        if inonly: sig.append('IN_ONLY')
        if not sig: sig=['NO_DRIVER']
        k='+'.join(sig)
        agg[k]+=1; nets_by_cat[k].add(net)
        ex_by_cat[k].append((b,des,pn,net,others))
    for k,v in agg.most_common():
        print(f'{v:4d} pins  {len(nets_by_cat[k]):3d} nets  {k}')
    print('--- details for categories not pure HC-logic driver ---')
    for k,v in agg.most_common():
        if k.startswith('DRV:') and '+' not in k: continue
        print(f'  [{k}] pins={v} nets={len(nets_by_cat[k])}')
        for b,des,pn,net,others in ex_by_cat[k][:60]:
            print(f'    {b:18s} {des}.{pn:4s} net={net}')
