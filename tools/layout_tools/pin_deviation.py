#!/usr/bin/env python3
"""计算排针对齐指标：每片芯片到其连接排针网络理想 y 的偏差总和/平均。

用法: python pin_deviation.py <dump.json> [out.txt]
输出: 偏差总和、平均、偏差最大的芯片列表(越小越好)
退出码: 恒 0 (仅报告)
"""
import json,sys,collections

SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

def calc(dump):
    comps={c['des']:c for c in dump['comps']}
    j=next((c for c in dump['comps'] if c['des'].startswith('J')),None)
    if not j:return None
    net_y=collections.defaultdict(list)
    for p in j['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
    net_y={n:sum(v)/len(v) for n,v in net_y.items()}
    rows=[]
    for des,c in comps.items():
        if not des.startswith('U'):continue
        jn=set(p['net'] for p in c['pins'] if p['net'] in net_y)
        if not jn:continue
        ideal=sum(net_y[n] for n in jn)/len(jn)
        rows.append((abs(c['y']-ideal),des,c['y'],ideal,len(jn)))
    rows.sort(reverse=True)
    return rows

def main():
    dump=json.load(open(sys.argv[1],encoding='utf-8'))
    outf=sys.argv[2] if len(sys.argv)>2 else None
    rows=calc(dump)
    lines=[]
    def p(s=''):lines.append(s);print(s)
    if not rows:
        p('无排针/芯片连接，无法计算偏差');return
    tot=sum(r[0] for r in rows)
    p(f'排针 y 偏差总和 = {tot:.0f}, 平均 = {tot/len(rows):.0f} mil (越小越好)')
    p('偏差最大的芯片:')
    for dev,des,y,ideal,n in rows[:15]:
        p(f'  {des:8s} 实际y={y:8.0f} 理想y={ideal:8.0f} 偏差={dev:7.0f} ({n}网络)')
    if outf:open(outf,'w',encoding='utf-8').write('\n'.join(lines)+'\n')

if __name__=='__main__':main()
