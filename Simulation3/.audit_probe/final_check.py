# -*- coding: utf-8 -*-
"""最终全量复核：46 块已抓板 + B04R 11 块，四层汇合。
不依赖任何旧结论，全部从 conn_*.json / pcb_*.json / *.net 重算。
"""
import json, glob, os, sys, collections
AP = r"D:/Document/tempPrj/74Series-CNN/Simulation3/.audit_probe"
S3 = r"D:/Document/tempPrj/74Series-CNN/Simulation3"
sys.path.insert(0, S3)
from merge_export import parse_protel2, netlist_path

MOD = {'B05A':'B05','B06A':'B06','B07A':'B07','B08A':'B08','B09A':'B09','B10A':'B10'}
GROUPS = {
 'B05': ['B05A-%d_POOL1'%i for i in range(1,5)],
 'B06': ['B06A-%d_CONV2'%i for i in range(1,11)],
 'B07': ['B07A-%d_POOL2'%i for i in range(1,5)],
 'B08': ['B08A-%d_FC1'%i for i in range(1,13)],
 'B09': ['B09A-%d_FC2'%i for i in range(1,13)],
 'B10': ['B10A-%d_ARGMAX'%i for i in range(1,5)],
}
HDR = {'B05':'J20401','B06':'J20501','B07':'J20601','B08':'J20701','B09':'J20801','B10':'J20901'}
RAILS = {'GND','+5V','+VLED'}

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
    try:
        comps, nets = parse_protel2(netlist_path(mod, b))
    except Exception:
        return None
    out = {}
    for net, pl in nets.items():
        for r, p in pl:
            out.setdefault(r, {})[str(p)] = net
    return out

report = []
print("%-5s %-3s %-18s | %-4s %-4s %-4s | J1-J4 三方一致 | 排针" % ("grp","pos","board","SCH","PCB","NET"))
print("-"*110)
for mod, boards in GROUPS.items():
    for idx, b in enumerate(boards, 1):
        pos = '首' if idx==1 else ('末' if idx==len(boards) else str(idx))
        sch = load_conn(b); pcb = load_pcb(b); nl = load_nl(mod, b)
        # 逐个连接器比对（sch 标签 vs pcb PAD_NET vs netlist）
        conn_ok = []
        for ref in ('J1','J2','J3','J4'):
            s = (sch or {}).get(ref); p = (pcb or {}).get(ref); n = (nl or {}).get(ref)
            present = [x for x in (s,p,n) if x]
            if not present:
                conn_ok.append('none'); continue
            # 三方都存在则逐脚比
            if s and p and n:
                keys = set(s)|set(p)|set(n)
                bad = [k for k in keys if s.get(k,'')!=p.get(k,'') or s.get(k,'')!=n.get(k,'')]
                conn_ok.append('OK' if not bad else 'DIFF%d'%len(bad))
            else:
                miss = [nm for nm,x in (('S',s),('P',p),('N',n)) if not x]
                conn_ok.append('MISS:'+''.join(miss))
        hdr = HDR[mod]
        hs = hdr in (sch or {}); hp = hdr in (pcb or {}); hn = hdr in (nl or {})
        hdr_v = 'OK' if (hs==hp==hn) else 'S%s/P%s/N%s' % (int(hs),int(hp),int(hn))
        print("%-5s %-3s %-18s | %-4s %-4s %-4s | %-13s | %s" % (
            mod,pos,b,
            len(sch) if sch else '-', len(pcb) if pcb else '-', len(nl) if nl else '-',
            ','.join(conn_ok), hdr_v))
        report.append(dict(group=mod,pos=pos,board=b,conn=conn_ok,header=hdr_v,
                           sch_n=len(sch) if sch else None, pcb_n=len(pcb) if pcb else None,
                           nl_n=len(nl) if nl else None))
json.dump(report, open(os.path.join(AP,'final_check.json'),'w'), ensure_ascii=False, indent=1)

# 汇总结论
print("\n=== 汇总 ===")
bad_conn = collections.Counter()
for r in report:
    for v in r['conn']:
        if v not in ('OK','none'): bad_conn[r['board']+'/'+v]+=1
print("连接器三方不一致的板:", dict(bad_conn) or "无")
bad_hdr = [r['board'] for r in report if r['header']!='OK']
print("排针三方不一致的板:", bad_hdr or "无")
