import re, glob, os, collections, json

D = '.work_route_20261205/bridge/netlists_final_20261211'

def parse_enet(path):
    s = open(path, encoding='utf-8', errors='replace').read()
    comps = {}
    for m in re.finditer(r'(?ms)^\[(.*?)^\]', s):
        blk = m.group(1).splitlines()
        des = pt = None
        for i, l in enumerate(blk):
            l = l.strip()
            if l == 'DESIGNATOR' and i + 1 < len(blk):
                des = blk[i + 1].strip()
            if l == 'PARTTYPE' and i + 1 < len(blk):
                pt = blk[i + 1].strip()
        if des:
            comps[des] = pt
    nets = {}
    for m in re.finditer(r'(?ms)^\(\r?\n(.*?)^\)', s):
        lines = m.group(1).splitlines()
        name = lines[0].strip()
        mem = []
        for l in lines[1:]:
            parts = l.strip().split()
            if not parts or '-' not in parts[0]:
                continue
            p = parts[0]
            tok = parts[1] if len(parts) > 1 else ''
            des, pnum = p.split('-', 1)
            pt = comps.get(des, '')
            pn = ''
            if pt and tok.startswith(pt + '-'):
                pn = tok[len(pt) + 1:]
            mem.append((des, pnum, pn, pt))
        nets[name] = mem
    return comps, nets

boards = {}
for f in sorted(glob.glob(D + '/*.enet')):
    b = os.path.basename(f)[:-5]
    boards[b] = parse_enet(f)

# global nets: same name across >1 board, not $, not / local
net_boards = collections.defaultdict(set)
for b, (c, n) in boards.items():
    for net in n:
        net_boards[net].add(b)

def is_global(net):
    return (not net.startswith('$')) and (not net.startswith('/')) and len(net_boards[net]) > 1

# Build universe: each net key = ('GLOBAL', name) or (board, name)
universe = collections.defaultdict(list)
for b, (c, n) in boards.items():
    for net, mem in n.items():
        key = ('GLOBAL', net) if is_global(net) else (b, net)
        for des, pnum, pn, pt in mem:
            universe[key].append((b, des, pnum, pn, pt))

# pin direction tables
def is_output(pt, pn):
    if pt in ('CD74HCT574EE4', 'SN74HCT574N', 'SN74HC574N'): return pn in {f'Q{i}' for i in range(8)}
    if pt in ('SN74HCT273N', 'SN74HC273N'): return pn in {f'{i}Q' for i in range(1, 9)}
    if pt in ('SN74HCT541N', 'SN74HC541'): return pn in {f'Y{i}' for i in range(1, 9)}
    if pt in ('CD74HC245E', 'SN74HC245N', 'SN74HCT245N3'):
        return pn in {f'A{i}' for i in range(1, 9)} | {f'B{i}' for i in range(1, 9)}
    if pt in ('SN74HC00N', 'SN74HC02N', 'SN74HC04N', 'SN74HC08N', 'SN74HC32AN', 'SN74HC86N'):
        return pn in {f'{i}Y' for i in range(1, 7)}
    if pt == 'SN74HC157N': return pn in {f'{i}Y' for i in range(1, 5)}
    if pt in ('CD74HC283E', 'SN74HC283N'): return pn in {f'S{i}' for i in range(4)} | {'COUT'}
    if pt == 'CD74HC74E': return pn in {'1Q', '1Q#', '2Q', '2Q#'}
    if pt == 'SN74HC161N': return pn in {'QA', 'QB', 'QC', 'QD', 'RCO'}
    if pt == 'SN74HC688N': return pn == '(P=Q)#'
    if pt in ('74HC138N', 'SN74HC138N', 'CD74HC238E', 'SN74HC238N'): return pn in {f'Y{i}' for i in range(8)}
    if pt == 'SN74HC148N': return pn in {'A0', 'A1', 'A2', 'GS', 'EO'}
    if pt in ('CD74HC85E', 'SN74HC85N'): return pn in {'(A>B)OUT', '(A<B)OUT', '(A=B)OUT'}
    if pt in ('AS6C6264-55PCN', 'AS6C62256-55PCN'): return pn in {f'DQ{i}' for i in range(8)}
    if pt in ('AT27C512R-70PU', 'W27C512-45Z', 'AT28C256-15PU'): return pn in {f'O{i}' for i in range(8)}
    if pt.startswith('S8050'): return pn in {'C', '3'}
    return False

def is_input(pt, pn):
    if pt == 'CD74HCT574EE4': return pn in {'CP', 'OE#'} | {f'D{i}' for i in range(8)}
    if pt == 'SN74HCT273N': return pn in {'CLK', 'CLR#'} | {f'{i}D' for i in range(1, 9)}
    if pt == 'SN74HCT541N': return pn in {'OE1', 'OE2'} | {f'A{i}' for i in range(1, 9)}
    if pt == 'SN74HCT245N3': return pn in {'DIR', '#OE'} | {f'A{i}' for i in range(1, 9)} | {f'B{i}' for i in range(1, 9)}
    return False

RAILS = {'GND', '+5V', '+VLED'}

def classify_member(m):
    b, des, pnum, pn, pt = m
    if des.startswith('J'): return 'CONN:' + b + ':' + des
    if des.startswith('R') or pt in ('Res_0402',) or (pt or '').startswith('0402WGF'): return 'RES'
    if pn in RAILS or pt in RAILS: return 'RAIL'
    if is_output(pt, pn): return 'DRV:' + pt
    if pt.startswith('S8050'): return 'Q'
    if des.startswith('D') or pt == 'HLMP-S301': return 'LED'
    if des.startswith('X') or pt == 'ACH-8.000MHZ-EK': return 'OSC'
    if des.startswith('SW'): return 'SW'
    if is_input(pt, pn): return 'IN_ONLY:' + pt
    return 'OTHER:' + pt

HCT = ['CD74HCT574EE4', 'SN74HCT273N', 'SN74HCT541N', 'SN74HCT245N3']

for t in HCT:
    print('\n' + '=' * 100)
    print('###', t)
    per_board = collections.defaultdict(list)
    for (scope, net), mem in universe.items():
        if scope == 'GLOBAL' and net in RAILS:
            continue
        for m in mem:
            b, des, pnum, pn, pt = m
            if pt != t or not is_input(pt, pn): continue
            others = [x for x in mem if not (x[0] == b and x[1] == des and x[2] == pnum)]
            per_board[b].append((des, pnum, pn, net, scope, others))
    # board summary
    for b in sorted(per_board):
        rows = per_board[b]
        cats = collections.Counter()
        ext = []
        for des, pnum, pn, net, scope, others in rows:
            classes = [classify_member(x) for x in others]
            non_power = [c for c in classes if c not in ('RAIL', 'RES')]
            drvs = sorted(set(c[4:] for c in classes if c.startswith('DRV:')))
            conns = sorted(set(c[5:] for c in classes if c.startswith('CONN:') and c[5:] != ''))
            # treat boards' own board-to-board connectors as connection, not source
            ext_conn = [c for c in conns if ('B12-' in c or 'J2110' in c)]
            has_drv = bool(drvs)
            if has_drv:
                key = 'DRV:' + '+'.join(drvs)
                if conns: key += ' +CONN'
            elif conns:
                key = 'CONN_ONLY'
                # check if only resistor + connector
            else:
                key = 'NO_DRV:' + '+'.join(sorted(set(non_power))) if non_power else 'NO_DRV_PULL'
            cats[key] += 1
            if conns and not has_drv:
                ext.append((des, pn, net, conns, non_power))
        print(f'  {b:18s} inst={len(set(x[0] for x in rows)):2d} inpins={len(rows):3d}  ' + ' | '.join(f'{k}:{v}' for k, v in cats.most_common(4)))
        for des, pn, net, conns, non_power in ext[:6]:
            print(f'      NO-DRV {des}.{pn} net={net} conns={conns[:3]} other={non_power[:4]}')
    # summary across all
    cats = collections.Counter()
    ext_all = []
    for b, rows in per_board.items():
        for des, pnum, pn, net, scope, others in rows:
            classes = [classify_member(x) for x in others]
            drvs = sorted(set(c[4:] for c in classes if c.startswith('DRV:')))
            conns = sorted(set(c[5:] for c in classes if c.startswith('CONN:')))
            has_drv = bool(drvs)
            if has_drv:
                key = 'DRV'
            elif conns:
                key = 'CONN_ONLY'
            else:
                key = 'NO_DRV'
            cats[key] += 1
            if not has_drv:
                ext_all.append((b, des, pn, net, conns[:5], [c for c in classes if c not in ('CONN:' + '',)]))
    print('  TOTAL input pins:', sum(len(v) for v in per_board.values()), dict(cats))
    # print non-DRV unique
    print('  --- pins without IC driver ---')
    for b, des, pn, net, conns, classes in ext_all[:200]:
        print(f'    {b:18s} {des}.{pn:5s} net={net:35s} conns={conns} classes={sorted(set(classes))}')
