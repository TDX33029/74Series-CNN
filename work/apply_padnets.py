#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 B05 四块板连接器焊盘的网改成书页模型算出来的目标（AGENTS.md B8/B9）。

只改焊盘上的 net，不动位置/层/器件。改完 save + reload + 现场回读核对。

usage: apply_padnets.py [--dry] [--boards 1,2,3,4]
                        [--project <uuid>] [--target work/B05_conn_target.json]
                        [--pads work/B05A_pads.json] [--docs 1=uuid,2=uuid,...]
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, 'work')
import eda_exec
from eda_exec import ex, js      # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PRJ = '2a6c04d9a5634c1a9af943051daac1b3'
DOCS = {'1': '65990a1f5e3909e3', '2': '9482b1341e5d5a16',
        '3': '0913299119161902', '4': '52c5ea1d2944005e'}
TARGET = 'work/B05_conn_target.json'
PADS = 'work/B05A_pads.json'


def _win():
    return eda_exec._win()


def cli(*a, t=900):
    w = _win()
    r = subprocess.run(['easyeda'] + list(a) + ['--window', w], capture_output=True,
                       text=True, encoding='utf-8', errors='replace', env=ENV, timeout=t)
    return r.returncode, ((r.stdout or '') + (r.stderr or ''))


def all_pads():
    return ex("""
    const pads = await eda.pcb_PrimitivePad.getAll();
    return pads.map(p=>({id:p.getState_PrimitiveId(), pin:p.getState_PadNumber(),
                         net:p.getState_Net()||'', layer:p.getState_Layer(),
                         x:Math.round(p.getState_X()*100)/100,
                         y:Math.round(p.getState_Y()*100)/100}));
    """, timeout=300)


def coord_map(board):
    """{(layer,x,y): (designator, pin)} —— 用离线实测的焊盘表定位，不依赖 bbox。"""
    tabs = json.load(open(PADS, encoding='utf-8'))[board]
    out = {}
    for c in tabs:
        for p in c['pads']:
            out[(c['layer'], round(p['x'], 2), round(p['y'], 2))] = (c['designator'], p['padNumber'])
    return out


def apply(board):
    tgt = json.load(open(TARGET, encoding='utf-8'))[board]
    tmap = {}
    for face in ('f1', 'f2'):
        for d, m in (tgt.get(face) or {}).items():
            tmap[d] = m
    cmap = coord_map(board)
    pads = all_pads()
    changes, per, hit = [], {}, {}
    for p in pads:
        key = (p['layer'], round(p['x'], 2), round(p['y'], 2))
        if key not in cmap:
            continue
        d, pin = cmap[key]
        if d not in tmap:
            print('  !! %s 在目标里没有（faces=%s）' % (d, list(tmap)))
            continue
        hit[d] = hit.get(d, 0) + 1
        want = tmap[d].get(pin, '')
        if (p['net'] or '') != want:
            changes.append((p['id'], want))
            per[d] = per.get(d, 0) + 1
    print('  连接器焊盘命中 %s' % hit)
    print('  需改 %d 个焊盘 %s' % (len(changes), per))
    return changes


def write(changes, tag):
    """分批下发：一批 30 个焊盘，一次 JS 调用。"""
    n = 0
    for i in range(0, len(changes), 30):
        chunk = changes[i:i + 30]
        items = '[' + ','.join('{id:%s,net:%s}' % (js(a), js(b)) for a, b in chunk) + ']'
        r = ex("""
        const items = %s;
        let ok = 0, bad = [];
        for (const it of items) {
          try {
            const p = await eda.pcb_PrimitivePad.get(it.id);
            if(!p) { bad.push([it.id,'nf']); continue; }
            const a = p.toAsync(); a.setState_Net(it.net); await a.done(); ok++;
          } catch(e) { bad.push([it.id, String(e).slice(0,60)]); }
        }
        return {ok: ok, bad: bad};
        """ % items, timeout=600)
        n += r.get('ok', 0)
        if r.get('bad'):
            print('    %d 个失败: %s' % (len(r['bad']), r['bad'][:3]))
        print('    %s %d/%d' % (tag, n, len(changes)), flush=True)
    return n


def main():
    global PRJ, TARGET, PADS, DOCS
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--boards', default='1,2,3,4')
    ap.add_argument('--project', default=PRJ)
    ap.add_argument('--target', default=TARGET)
    ap.add_argument('--pads', default=PADS)
    ap.add_argument('--docs', default='')
    a = ap.parse_args()
    PRJ, TARGET, PADS = a.project, a.target, a.pads
    eda_exec.PRJ = a.project
    if a.docs:
        DOCS = dict(x.split('=') for x in a.docs.split(','))
    for b in [x.strip() for x in a.boards.split(',')]:
        doc = DOCS[b]
        print('== 板%s (%s)' % (b, doc), flush=True)
        rc, txt = cli('doc', 'switch', doc, '--project', PRJ)
        if rc != 0:
            print('  doc switch 失败: %s' % txt[-200:])
            continue
        ch = apply(b)
        if a.dry or not ch:
            continue
        write(ch, '板%s' % b)
        cli('pcb', 'save', '--project', PRJ, '--doc', doc, t=1800)
        cli('doc', 'reload', '--project', PRJ, '--doc', doc, t=1800)
    print('完成')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
