#!/usr/bin/env python3
# 只读比对: 底板原理图每页连接器引脚网 vs 底板PCB焊盘网(同位号逐脚)
import json, sys, glob, os, collections

PWR = ('GND', '+5V', '+VLED')

def sch_pins(path):
    d = json.load(open(path, encoding='utf-8'))
    comps = (d.get('result') or {}).get('components') or []
    out = {}
    for c in comps:
        ds = c.get('designator')
        pins = c.get('pins') or []
        if not ds or len(pins) < 60:
            continue
        m = {}
        for p in pins:
            try: pn = int(p.get('pinNumber'))
            except Exception: continue
            m[pn] = p.get('net') or ''
        out[ds] = m
    return out

def pcb_pins(path):
    d = json.load(open(path, encoding='utf-8'))
    comps = (d.get('result') or {}).get('components') or []
    out = {}
    for c in comps:
        ds = c.get('designator')
        pads = c.get('pads') or []
        if len(pads) < 60:
            continue
        m = {}
        for pd in pads:
            try: pn = int(pd.get('padNumber'))
            except Exception: continue
            m[pn] = pd.get('net') or ''
        out[ds] = m
    return out

if __name__ == '__main__':
    pcb = pcb_pins('.work_route_20261205/bridge/CONN_pcb_list.json')
    dirp = '.work_route_20261205/bridge/conn_check'
    tot_diff = 0
    for f in sorted(glob.glob(dirp + '/CONN_*.json')):
        sch = sch_pins(f)
        for ds, sm in sch.items():
            pm = pcb.get(ds)
            if pm is None:
                print(f'{ds}: SCH有而PCB无位号')
                continue
            diffs = []
            for pn in sorted(set(sm) | set(pm)):
                a, b = sm.get(pn, '<缺>'), pm.get(pn, '<缺>')
                if a != b:
                    diffs.append((pn, a, b))
            tot_diff += len(diffs)
            if diffs:
                print(f'== {ds}: 原理图vsPCB 差异 {len(diffs)} 脚 ==')
                for pn, a, b in diffs[:70]:
                    print(f'   pin{pn}: SCH={a!r} PCB={b!r}')
                if len(diffs) > 70:
                    print(f'   ... 余 {len(diffs)-70} 脚')
            else:
                print(f'{ds}: 原理图==PCB 64/64 一致')
    print(f'TOTAL diffs={tot_diff}')
