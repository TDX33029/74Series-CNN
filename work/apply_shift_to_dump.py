#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 `pcb_bN.json` 的 IC 上移量应用到现有 dump 上（纯离线，用于「试布验证」）。

## 干什么

不等 EDA 真正改布局，先把 dump 里**正面 IC 的所有焊盘 y** 加上位移量，
生成一份 `dumps_shift/<board>.json`，用它跑一次离线布线：
如果失败网从 30 降到个位数，就说明「上移有效」，值得投入 10 小时去做真布局。

## 只动 IC，不动 LED / 背面件 / 连接器

判据与 `shift_ic_blocks.py` 一致：`kind == 'IC'`、`layer == 1`、不是 `J*`。
dump 里没有 `kind` 字段，所以按 **布局文件（pcb_bN.json）的 IC ref 集合**匹配。

usage:
  apply_shift_to_dump.py <board> [--shift auto] [--outdir ...]
"""
import argparse
import json
import os

ROOT = 'D:/Document/tempPrj/74Series-CNN'
AUTH = os.path.join(ROOT, 'tools/split_rebuild_20261126/.work/auth')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
OUTD = os.path.join(ROOT, '.work_route_20261205/dumps_shift')
CONN_TOP_Y0 = 2797.766


def log(s):
    print(s, flush=True)


def is_conn_ref(ref):
    r = ref[1:] if ref.startswith('J') else ''
    return ref.startswith('J') and r.isdigit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('board')
    ap.add_argument('--shift', default='auto')
    ap.add_argument('--outdir', default=OUTD)
    a = ap.parse_args()
    b = a.board
    g, no = b.rsplit('_b', 1)
    lf = os.path.join(AUTH, '%s_pcb_b%s.json' % (g, no))
    dp = os.path.join(DUMPS, b + '.json')
    for p in (lf, dp):
        if not os.path.exists(p):
            log('!! 缺 %s' % p)
            return 2
    lay = json.load(open(lf, encoding='utf-8'))
    parts = lay.get('parts') or []
    ics = {p['ref'] for p in parts
           if p.get('kind') == 'IC' and p.get('layer') == 1
           and not is_conn_ref(p.get('ref') or '')}
    if not ics:
        log('!! 布局里没有 IC')
        return 2
    # 位移量：必须用 **bbox 中心** 对照，不能用 anchor（G4/K40）。
    # dump 的 `y` 是封装 anchor；`pcb_bN.json` 的 `y` 是 bbox 中心。
    # 实测 B08A_b3：按 anchor 比会出现 297 的众数（7/12 不一致），
    # 按 bbox 中心比则是**精确的 300.0**（12/12 一致）。
    d = json.load(open(dp, encoding='utf-8'))
    # `--shift <数值>`：显式指定位移量，**跳过**「布局 vs dump 求差」这条路。
    # 用途：批量生成「假想上移版」做云端对照实验时，布局文件还没改（EDA 未验证前
    # 不该改 pcb_bN.json，K65），此时差值恒为 0，只能显式给位移量。
    if str(a.shift).lower() != 'auto':
        try:
            shift = float(a.shift)
        except ValueError:
            log('!! --shift 只接受 auto 或数值，收到 %r' % a.shift)
            return 2
        if shift <= 0:
            log('!! 位移量必须 > 0')
            return 2
        log('%s：显式指定位移 %.1f mil（%d 个 IC）' % (b, shift, len(ics)))
        return _apply(d, ics, shift, b, a.outdir)
    diffs = []
    for c in d['components']:
        des = c.get('designator')
        if des not in ics:
            continue
        lp = next((q for q in parts if q['ref'] == des), None)
        if not lp:
            continue
        bb = c.get('bbox') or {}
        ctr = ((float(bb.get('minY') or 0) + float(bb.get('maxY') or 0)) / 2.0
               if bb.get('minY') is not None else float(c.get('y') or 0))
        diffs.append(float(lp['y']) - ctr)
    if not diffs:
        log('!! dump 与布局的 IC 名称对不上')
        return 2
    from collections import Counter
    cnt = Counter(round(x) for x in diffs)
    shift, n_same = cnt.most_common(1)[0]
    frac = n_same / len(diffs)
    log('%s：%d 个 IC 按 bbox 中心对照，位移 = %d mil（%d/%d 一致 = %.0f%%）'
        % (b, len(diffs), shift, n_same, len(diffs), 100 * frac))
    if frac < 0.9:
        log('  ⚠ 一致率 < 90%%，dump 与布局可能不同源，拒绝继续（先查 G4/K40）')
        return 3
    if shift == 0:
        log('位移为 0，无需处理')
        return 0
    return _apply(d, ics, shift, b, a.outdir)


def _apply(d, ics, shift, b, outdir):
    """把 shift 应用到 dump 的 IC（焊盘 y / bbox y / 封装 y），写 <outdir>/<b>.json。"""
    # 应用：只改 IC 的焊盘 y 与 bbox y
    moved_pads = 0
    moved_comps = 0
    for c in d['components']:
        if c.get('designator') not in ics:
            continue
        moved_comps += 1
        c['y'] = round(float(c.get('y') or 0) + shift, 3)
        bb = c.get('bbox') or {}
        if bb:
            bb['minY'] = round(float(bb.get('minY') or 0) + shift, 3)
            bb['maxY'] = round(float(bb.get('maxY') or 0) + shift, 3)
        for q in c.get('pads') or []:
            q['y'] = round(float(q.get('y') or 0) + shift, 3)
            moved_pads += 1
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, b + '.json')
    json.dump(d, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    log('  ✅ %d 个 IC / %d 个焊盘上移 %.1f mil -> %s'
        % (moved_comps, moved_pads, shift, out))
    # 自检：IC 最低点与底部连接器带的关系
    ys = []
    for c in d['components']:
        if c.get('designator') in ics:
            bb = c.get('bbox') or {}
            if bb.get('minY') is not None:
                ys.append(bb['minY'])
    if ys:
        log('  上移后 IC 最低 bbox.minY = %.1f（原底部连接器带上缘 430.2）' % min(ys))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
