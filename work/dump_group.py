#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按组清铜 + 导出每板 dump（布线输入）。

顺序（每板）：rip-up（全板）→ save → doc reload → pcb dump --include-copper
清铜是必须的：焊盘网改过之后旧铜全错，且不清铜 dump 里会带进旧走线，
布线器把它们当障碍绕，写板时又被 rip-up 掉，计划与实物就对不上（K56）。

usage: dump_group.py B06A_CONV2 [--boards 1,2] [--outdir DIR]
输出：<outdir>/<组>_bN.json
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import groups as G

OUT = 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/dumps'


def one(proj, group, no, doc, outdir):
    tgt = os.path.join(outdir, '%s_b%d.json' % (group, no))
    rc, txt = G.call(proj, ['pcb', 'rip-up', '--doc', doc], 900)
    info = ''
    if rc == 0:
        d = G.jl(txt) or {}
        info = 'rip %s' % {k: d.get(k) for k in ('tracks', 'vias', 'removed')}
    else:
        info = 'rip FAILED %s' % txt.strip()[-100:]
    G.call(proj, ['pcb', 'save', '--doc', doc], 1800)
    G.call(proj, ['doc', 'reload', '--doc', doc], 1800)
    rc2, txt2 = G.call(proj, ['pcb', 'dump', '--include-copper', '--out', tgt,
                              '--doc', doc], 1800)
    ok = os.path.exists(tgt) and os.path.getsize(tgt) > 10000
    size = os.path.getsize(tgt) if os.path.exists(tgt) else 0
    G.log('板%-2d %s %s dump=%s(%d B)' % (no, info, 'OK' if ok else 'FAIL', os.path.basename(tgt), size))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('group')
    ap.add_argument('--boards', default='')
    ap.add_argument('--outdir', default=OUT)
    ap.add_argument('--skip-existing', action='store_true')
    a = ap.parse_args()
    proj = G.proj_of(a.group)
    ds = G.docs(a.group)
    want = [int(x) for x in a.boards.split(',')] if a.boards else sorted(ds)
    os.makedirs(a.outdir, exist_ok=True)
    G.log('== dump %s proj=%s 板=%s' % (a.group, proj, want))
    with G.lock('dump-' + a.group):
        G.ensure_project(proj)
        bad = []
        for no in want:
            tgt = os.path.join(a.outdir, '%s_b%d.json' % (a.group, no))
            if a.skip_existing and os.path.exists(tgt) and os.path.getsize(tgt) > 10000:
                G.log('板%-2d 已有 dump，跳过' % no)
                continue
            if not one(proj, a.group, no, ds[no]['pcb'], a.outdir):
                bad.append(no)
    json.dump({'group': a.group, 'ok': [n for n in want if n not in bad], 'bad': bad,
               'outdir': a.outdir},
              open(os.path.join(a.outdir, '%s_index.json' % a.group), 'w',
                   encoding='utf-8'), ensure_ascii=False, indent=1)
    G.log('== 完成，失败 %s' % bad)
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
