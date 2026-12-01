# -*- coding: utf-8 -*-
"""57 块板全量三源交叉：原理图标签 / 网表网名 / PCB PAD_NET。"""
import json, os, sys, collections
AP = r"D:/Document/tempPrj/74Series-CNN/Simulation3/.audit_probe"
S3 = r"D:/Document/tempPrj/74Series-CNN/Simulation3"
sys.path.insert(0, S3)
from merge_export import parse_protel2, netlist_path

GROUPS = {
 'B04': ['B04R_CONV1-%d'%i for i in range(1,12)],
 'B05': ['B05A-%d_POOL1'%i for i in range(1,5)],
 'B06': ['B06A-%d_CONV2'%i for i in range(1,11)],
 'B07': ['B07A-%d_POOL2'%i for i in range(1,5)],
 'B08': ['B08A-%d_FC1'%i for i in range(1,13)],
 'B09': ['B09A-%d_FC2'%i for i in range(1,13)],
 'B10': ['B10A-%d_ARGMAX'%i for i in range(1,5)],
}
HDR = {'B05':'J20401','B06':'J20501','B07':'J20601','B08':'J20701','B09':'J20801','B10':'J20901'}

def load_conn(b):
    p = os.path.join(AP, 'conn_%s.json' % b)
    if not os.path.exists(p): return None
    d = json.load(open(p, encoding='utf-8'))
    cid = {c.get('id'): c.get('ref') for c in (d.get('components') or [])}
    nid = {n.get('id'): n.get('name') for n in (d.get('nets') or [])}
    pins = {}
    for c in (d.get('connections') or []):
        r = cid.get(c.get('componentId'))
        if r: pins.setdefault(r, {})[str(c.get('pinNumber'))] = nid.get(c.get('netId'), '')
    return pins

def load_pcb(b):
    p = os.path.join(AP, 'pcb_%s.json' % b)
    if not os.path.exists(p): return None
    d = json.load(open(p, encoding='utf-8'))
    out = {}
    for c in (d.get('components') or []):
        r = c.get('designator')
        if r: out[r] = {str(x.get('padNumber')): (x.get('net') or '') for x in (c.get('pads') or [])}
    return out

def load_nl(mod, b):
    try: comps, nets = parse_protel2(netlist_path(mod, b))
    except Exception: return None
    out = {}
    for net, pl in nets.items():
        for r, p in pl: out.setdefault(r, {})[str(p)] = net
    return out

res = []
for mod, boards in GROUPS.items():
    for idx, b in enumerate(boards, 1):
        pos = 'first' if idx==1 else ('last' if idx==len(boards) else str(idx))
        sch, pcb, nl = load_conn(b), load_pcb(b), load_nl(mod, b)
        rec = dict(group=mod, pos=pos, board=b,
                   sch_n=len(sch) if sch else None, pcb_n=len(pcb) if pcb else None,
                   nl_n=len(nl) if nl else None, conns={}, hdr=None, issues=[])
        allrefs = set()
        for src in (sch, pcb, nl):
            if src: allrefs |= set(src)
        jrefs = sorted(r for r in allrefs if r.startswith('J'))
        for ref in jrefs:
            s, p, n = (sch or {}).get(ref), (pcb or {}).get(ref), (nl or {}).get(ref)
            if not (s or p or n): continue
            cnt = sum(1 for x in (s,p,n) if x)
            if s and p and n:
                keys = set(s)|set(p)|set(n)
                bad = [k for k in keys if not (s.get(k,'')==p.get(k,'')==n.get(k,''))]
                rec['conns'][ref] = dict(state='3way', pins=len(keys), diff=len(bad),
                                         diff_ex=[[k,s.get(k,''),p.get(k,''),n.get(k,'')] for k in sorted(bad, key=lambda x:int(x) if x.isdigit() else 0)[:3]])
                if bad: rec['issues'].append('%s:3way-diff%d'%(ref,len(bad)))
            else:
                miss = [nm for nm,x in (('SCH',s),('PCB',p),('NET',n)) if not x]
                rec['conns'][ref] = dict(state='partial', pins=len((s or p or n)), missing=miss)
                rec['issues'].append('%s:missing-%s'%(ref,'+'.join(miss)))
        hdr = HDR.get(mod)
        if hdr:
            hs, hp, hn = hdr in (sch or {}), hdr in (pcb or {}), hdr in (nl or {})
            rec['hdr'] = dict(sch=hs, pcb=hp, nl=hn)
            if not (hs==hp==hn): rec['issues'].append('HDR:%s sch=%s pcb=%s net=%s'%(hdr,hs,hp,hn))
        res.append(rec)

json.dump(res, open(os.path.join(AP,'final_all57.json'),'w'), ensure_ascii=False, indent=1)

print("=== 57 板全量汇总 ===")
print("板总数:", len(res))
tot_issue = [r for r in res if r['issues']]
print("有问题板数:", len(tot_issue))
print()
print("%-5s %-6s %-18s %-5s %-5s %-5s %s" % ("grp","pos","board","SCH","PCB","NET","issue"))
for r in res:
    print("%-5s %-6s %-18s %-5s %-5s %-5s %s" % (
        r['group'], r['pos'], r['board'], r['sch_n'], r['pcb_n'], r['nl_n'],
        ';'.join(r['issues']) if r['issues'] else 'OK'))
print()
print("=== 问题分组 ===")
cat = collections.defaultdict(list)
for r in res:
    for i in r['issues']:
        if i.startswith('HDR:'): cat['排针三源不一致'].append((r['board'], i))
        elif 'missing-PCB' in i: cat['PCB 缺器件'].append((r['board'], i))
        elif 'missing-SCH' in i: cat['原理图缺器件'].append((r['board'], i))
        elif '3way-diff' in i: cat['三方逐脚不一致'].append((r['board'], i))
for k, v in cat.items():
    print('\n[%s] %d 项' % (k, len(v)))
    for b, i in v: print('   ', b, '|', i)
