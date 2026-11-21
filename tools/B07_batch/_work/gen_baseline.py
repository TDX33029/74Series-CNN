import json, sys, os, collections, datetime

uuid_expected, board_path, netlist_dir, out_path = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
d = json.load(open(board_path, encoding='utf-8'))
comps = d['comps']

def kind(des):
    if des.startswith('LED'): return 'LED'
    if des.startswith('RP'): return 'RP'
    if des.startswith('U'): return 'U'
    if des.startswith('Q'): return 'Q'
    if des.startswith('R'): return 'R'
    if des.startswith('J'): return 'J'
    return 'OTHER'

def inside(c):
    return 0 <= c['x'] <= 3937 and -3228 <= c['y'] <= 0

def pins_str(c):
    parts=[]
    for p in c['pins']:
        parts.append(f"{p['n']}@({p['x']},{p['y']})={p['net']}")
    return ','.join(parts)

def comp_line(c):
    return (f"  {c['des']:<14} x={c['x']:>10} y={c['y']:>10} rot={c['rot']:>4} "
            f"layer={c['layer']} fp={c['fp']} pins[{pins_str(c)}]")

counts = collections.Counter(kind(c['des']) for c in comps)
pad_total = d['nPads']

# netlist net-group counts: count '^($' blocks in each .net
netcounts={}
if os.path.isdir(netlist_dir):
    for fn in sorted(os.listdir(netlist_dir)):
        if fn.lower().endswith('.net'):
            txt=open(os.path.join(netlist_dir,fn),encoding='utf-8',errors='replace').read().splitlines()
            netcounts[fn]=sum(1 for ln in txt if ln.strip()=='(')

# outline
ol=d['outline'][0]
poly=ol['polygon']
if poly and poly[0]=='R':
    fw,fh=poly[3],poly[4]
    size=f"{fw:.2f} x {fh:.2f} mil ({fw*0.0254:.1f} x {fh*0.0254:.1f} mm)"
else:
    size='n/a'

out=[]
out.append(f"# {os.path.basename(board_path).replace('_board.json','')} 固定对象基线（阶段1从 EDA 重新导出，唯一事实来源）")
out.append(f"导出时间: {datetime.datetime.now().isoformat(timespec='seconds')}")
out.append(f"doc uuid: {d['doc']['uuid']}  期望: {uuid_expected}  {'一致' if d['doc']['uuid']==uuid_expected else '不一致!!'}")
out.append(f"器件总数: {d['n']}  焊盘总数(allPads): {pad_total}  网表文件数: {len(netcounts)}")
out.append(f"网表网络组数: {netcounts}")
out.append(f"器件分类计数: U={counts['U']} LED={counts['LED']} Q={counts['Q']} R={counts['R']} RP={counts['RP']} J={counts['J']}")
out.append("")
out.append("## 板框 outline (polyline polygon, layer 11)")
out.append(f"  板框尺寸: {size}")
out.append(f"  layer={ol['layer']} polygon={poly}")
out.append(f"  板框约束区间(题设): x[0,3937] y[-3228,0]")
out.append("")

for k,title in [('J','J 固定对象'),('LED','LED 固定对象'),('Q','Q 固定对象'),('R','R 固定对象'),('RP','RP 固定对象'),('U','U 类别（y符号探测对象）')]:
    out.append(f"## {title}")
    for c in comps:
        if kind(c['des'])==k:
            out.append(comp_line(c))
    out.append("")

out.append("## 坐标系探测（y符号 / J y值 / 板内统计）")
for k in ['U','LED','Q','R','RP','J']:
    ys=[c['y'] for c in comps if kind(c['des'])==k]
    if ys:
        neg=sum(1 for y in ys if y<0); pos=sum(1 for y in ys if y>0); zero=sum(1 for y in ys if y==0)
        out.append(f"  {k:<4} y符号/范围: n={len(ys)} 正={pos} 负={neg} 零={zero} min={min(ys)} max={max(ys)}")
for c in comps:
    if kind(c['des'])=='J':
        py=[p['y'] for p in c['pins']]
        out.append(f"  J {c['des']}: center_y={c['y']} pins_y范围=[{min(py)},{max(py)}] pins={len(py)}")
# LED pitch grouping (unique |diff| counts)
leds=sorted([c for c in comps if kind(c['des'])=='LED'], key=lambda c:c['y'])
pitches=[round(abs(leds[i]['y']-leds[i-1]['y']),2) for i in range(1,len(leds))]
grp=collections.Counter(pitches)
out.append(f"  LED节距分组(相邻|y|差): {dict(grp)} (n={len(leds)}, 共{len(pitches)}段)")
# backside SMD x range + layer (Q/R/RP are the backside module parts in these boards)
for k in ['Q','R','RP']:
    cs=[c for c in comps if kind(c['des'])==k]
    if cs:
        xs=[c['x'] for c in cs]
        layers=sorted(set(c['layer'] for c in cs))
        out.append(f"  {k} layer={layers} x范围=[{min(xs)},{max(xs)}] n={len(cs)}")
# ★ internal counts
out.append("  ★板内器件统计 (x[0,3937] y[-3228,0]):")
for k in ['U','LED','Q','R']:
    cs=[c for c in comps if kind(c['des'])==k]
    ins=[c for c in cs if inside(c)]
    outs=[(c['des'],c['x'],c['y']) for c in cs if not inside(c)]
    out.append(f"    {k}: {len(ins)}/{len(cs)} 在板内; 板外 {len(outs)} 个")
    if outs:
        samp=', '.join(f"{a}({b},{c})" for a,b,c in outs[:6])
        out.append(f"      板外样例(至多6): {samp}")

open(out_path,'w',encoding='utf-8').write('\n'.join(out)+'\n')
print('baseline written:',out_path, 'lines=',len(out))
