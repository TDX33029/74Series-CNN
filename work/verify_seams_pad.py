#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""接缝验证（焊盘级，唯一正确判据）。

B8 用户定稿：装配时「上板反面(L2) 贴着下板正面(L1)」，四边对齐、俯视重合
⇒ **同坐标的两个焊盘必须是同一个网**。不做镜像、不做旋转、不做偏移。

所以判据只有一条：
   板N.L2 上 (x,y) 的焊盘网名  ==  板N+1.L1 上 (x,y) 的焊盘网名

K73/K76 的教训：L2 的奇偶行与 L1 相反，按**脚号**比对会整体错开 220.5 mil
（我第一版判据就是这么错的，报了 40 道"MISMATCH"，全是假阳性）。
**必须按焊盘坐标**。

数据源：官方桥 `eda.pcb_PrimitivePad.getAll()`（D2 原理图/官方通道），
逐板打开 PCB 读焊盘，全在内存比对，不落中间文件。

usage: verify_seams_pad.py [--groups B05A_POOL1,B06A_CONV2] [--tol 0.5]
"""
import argparse
import collections
import json
import os
import sys
import time
import urllib.request

ROOT = 'D:/Document/tempPrj/74Series-CNN'
BRIDGE = 'http://localhost:49620'
TOP = 3228.3465          # 板高（A1：82mm）

GROUPS = collections.OrderedDict([
    ('B05A_POOL1',  ('2a6c04d9a5634c1a9af943051daac1b3', 4)),
    ('B06A_CONV2',  ('e454e80a3103434389e53635d4a89db0', 10)),
    ('B07A_POOL2',  ('78a055e2e4a14292a593ca57aec5a066', 4)),
    ('B08A_FC1',    ('197637d5cdfa4d5cbfd230d61ead03b7', 12)),
    ('B09A_FC2',    ('dd45b3642e5d47e3ac763f4cfff3b711', 12)),
    ('B10A_ARGMAX', ('5e8116b7091c4a7cbbeb685238d0ff3b', 4)),
])
POWER = {'GND', '+5V', '+VLED', 'VCC', 'VDD'}


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def ex(code, timeout=900):
    req = urllib.request.Request(
        BRIDGE + '/execute',
        data=json.dumps({'code': code}).encode('utf-8'),
        headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    if not d.get('success'):
        raise RuntimeError(str(d.get('error'))[:300])
    return d.get('result')


def open_project(uuid):
    cur = json.loads(ex('var p=await eda.dmt_Project.getCurrentProjectInfo();'
                        'return JSON.stringify({u:p.uuid});'))
    if cur.get('u') == uuid:
        return
    ok = ex('return String(await eda.dmt_Project.openProject("%s"))' % uuid)
    if str(ok).lower() != 'true':
        raise RuntimeError('openProject %s -> %s' % (uuid[:8], ok))
    time.sleep(3)


def boards_of():
    r = ex('var b=await eda.dmt_Board.getAllBoardsInfo();'
           'return JSON.stringify(b.map(function(x){return {n:x.name,'
           'p:x.pcb&&x.pcb.uuid};}));')
    return json.loads(r)


def pads_of(pcb_uuid):
    """读某块 PCB 的全部焊盘：[{n,x,y,l,num}]。l: 1=正面, 2=反面。"""
    code = '''
    var tabId = await eda.dmt_EditorControl.openDocument("%s");
    await new Promise(function(r){setTimeout(r,1500);});
    var pads = await eda.pcb_PrimitivePad.getAll();
    var out = pads.map(function(p){
      return {n:(p.net||p.netName||""), x:p.x, y:p.y,
              l:(p.layer||p.layerId), num:(p.number||p.padNumber||"")};
    });
    try{ await eda.dmt_EditorControl.closeDocument(tabId);}catch(e){}
    return JSON.stringify(out);
    ''' % pcb_uuid
    r = ex(code)
    return json.loads(r) if r else []


def sample_nets(board, idx, layer, tol=0.6):
    """焊盘网名，按 (x,y) 取：只保留连接器区域的焊盘（J 起头位号的封装）。

    由于 `getAll()` 不含位号，改用「层 + 坐标落在连接器带内」筛选：
    连接器带 = y < 431 或 y > 2798（K27 实测 bbox）。
    """
    d = collections.defaultdict(list)
    for p in board:
        if int(p.get('l') or 0) != layer:
            continue
        y = float(p.get('y') or 0)
        if not (y < 431 or y > 2798):
            continue
        d[(round(float(p['x']), 1), round(y, 1))].append(p.get('n') or '')
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--groups', default='')
    ap.add_argument('--tol', type=float, default=0.6)
    a = ap.parse_args()
    want = [g for g in (a.groups.split(',') if a.groups else []) if g] \
        or list(GROUPS)

    allres = []
    for g in want:
        uuid, n = GROUPS[g]
        log('=== %s (%d 板) %s' % (g, n, uuid[:8]))
        open_project(uuid)
        bs = [b for b in boards_of() if b['n'].startswith(g[:3] + 'A-')]
        bs.sort(key=lambda x: int(''.join(c for c in x['n'].split('-')[-1]
                                          if c.isdigit()) or 0))
        if len(bs) != n:
            log('  !! 板数不符：找到 %d，期望 %d' % (len(bs), n))
        # 只用每块板的 J3/J4(L2) 与 J1/J2(L1)，靠 y 带区分
        cache = {}
        for b in bs:
            cache[b['n']] = pads_of(b['p'])
            log('  %-22s 焊盘 %d' % (b['n'], len(cache[b['n']])))
        for i in range(len(bs) - 1):
            up, dn = bs[i], bs[i + 1]
            # 上板 L2 下侧（y 小）与下板 L1 上侧（y 大）
            u2 = sample_nets(cache[up['n']], i, 2)
            d1 = sample_nets(cache[dn['n']], i + 1, 1)
            # B8：同坐标必须同网。上板 y≈95 与下板 y≈3133 是同一物理位置吗？
            # 装配是「反面对正面、俯视重合」，所以 L2 的 y 与 L1 的 y 直接相等。
            hit = both = diff = 0
            bads = []
            for (x, y), nets in u2.items():
                k = (x, y)
                if k not in d1:
                    continue
                hit += 1
                nu = nets[0]
                nd = d1[k][0]
                if nu == nd:
                    both += 1
                else:
                    diff += 1
                    if len(bads) < 4:
                        bads.append((x, y, nu, nd))
            log('  %-14s <-> %-14s 同坐标焊盘 %3d，同网 %3d，异网 %3d %s'
                % (up['n'], dn['n'], hit, both, diff,
                   'OK' if diff == 0 and hit else 'CHECK'))
            for x, y, nu, nd in bads:
                log('      (%.1f,%.1f) 上=%-22s 下=%s' % (x, y, nu, nd))
            allres.append({'group': g, 'up': up['n'], 'down': dn['n'],
                           'same_xy': hit, 'same_net': both, 'diff_net': diff,
                           'samples': bads})
    out = os.path.join(ROOT, '.b11_work/seam_pad_report.json')
    json.dump(allres, open(out, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    nd = sum(r['diff_net'] for r in allres)
    log('SEAMDONE 接缝 %d 道，异网焊盘 %d -> %s'
        % (len(allres), nd, out))
    return 0 if nd == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
