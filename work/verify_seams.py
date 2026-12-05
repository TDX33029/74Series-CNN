#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""接缝焊盘级验收（只读，独立于生成器）。

判据只有一条（AGENTS.md B8）：
  第 N 叶的反面(L2) 贴着 第 N+1 叶的正面(L1)，四边对齐 ⇒
  两个连接器的焊盘坐标集合必须完全相同，且同一坐标上的网名必须相同。

本脚本从**编辑器现场**读（pcb list --include-pads），不读磁盘 dump，
也不调用分配逻辑，所以能用来自查生成器是否又在自说自话。

usage: verify_seams.py B06A_CONV2 [--json out.json]
       工程 uuid 与板号→文档映射取自 split_projects.json（groups.py）。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groups as G


def padmap(rec, layer):
    out = {}
    for c in (rec.get('result') or rec or {}).get('components') or []:
        d = str(c.get('designator') or '').upper()
        if d not in ('J1', 'J2', 'J3', 'J4') or c.get('layer') != layer:
            continue
        for p in c.get('pads') or []:
            out[(round(float(p['x']), 2), round(float(p['y']), 2))] = (p.get('net') or '')
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    group = args[0] if args else 'B05A_POOL1'
    if group not in G.ORDER:                       # 允许只给 B06A 前缀
        hit = [g for g in G.ORDER if g.startswith(group)]
        if len(hit) == 1:
            group = hit[0]
    proj = G.proj_of(group)
    ds = G.docs(group)
    out_json = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else ''
    rep = {'group': group, 'project': proj, 'seams': []}
    bad = 0
    with G.lock('verify-seams'):
        G.ensure_project(proj)
        nos = sorted(ds)
        G.log('== %s: %d 块 PCB proj=%s' % (group, len(nos), proj))
        seen = {}
        for no in nos:
            rc, txt = G.call(proj, ['pcb', 'list', '--include-pads', '--doc', ds[no]['pcb']], 1800)
            rec = G.jl(txt) or {}
            seen[no] = rec
            G.log('  %-26s ok=%s' % (ds[no]['name'], rec.get('ok')))
        for a, b in zip(nos, nos[1:]):
            up = padmap(seen[a], 2)          # 第 2N 面
            dn = padmap(seen[b], 1)          # 第 2N+1 面
            common = set(up) & set(dn)
            diff = [p for p in common if up[p] != dn[p]]
            func_bad = [p for p in diff if up[p] and up[p] not in G.POWER]
            ok = (not diff) and set(up) == set(dn) and bool(up) and bool(dn)
            G.log('  %s 反面(%d) || %s 正面(%d): 同坐标 %d, 网不同 %d (含功能网 %d), '
                  '仅左 %d, 仅右 %d  %s'
                  % (ds[a]['name'].split('_')[0], len(up), ds[b]['name'].split('_')[0],
                     len(dn), len(common), len(diff), len(func_bad),
                     len(set(up) - set(dn)), len(set(dn) - set(up)),
                     'PASS' if ok else 'FAIL'))
            for p in diff[:6]:
                G.log('     %s: %s | %s' % (p, up[p] or '<空>', dn[p] or '<空>'))
            rep['seams'].append(dict(a=ds[a]['name'], b=ds[b]['name'],
                                     common=len(common), diff=len(diff), ok=bool(ok)))
            bad += 0 if ok else 1
    if out_json:
        json.dump(rep, open(out_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    G.log('结论: %s' % ('全部接缝焊盘级一致' if not bad else '%d 道接缝不一致' % bad))
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
