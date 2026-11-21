#!/usr/bin/env python3
"""对比 _after.json 与阶段1 board.json 的固定对象(J/LED/Q/R/RP 及板框polygon)是否逐项0变动。
仅比较 des/x/y/rot/layer/fp/bbox/pins 与 outline polygon（坐标与焊盘位置）。
用法: python -I compare_fixed.py <phase1_board.json> <after.json>
退出码 0=固定对象全部未变, 1=有变动
"""
import json, sys

FIXED_PREFIX = ('J', 'LED', 'Q', 'R', 'RP')  # U 为唯一允许变动对象


def is_fixed(des):
    des = des or ''
    if des.startswith('U'):
        return False
    return des.startswith(FIXED_PREFIX)


def sig_comp(c):
    return {
        'des': c.get('des'), 'x': c.get('x'), 'y': c.get('y'), 'rot': c.get('rot'),
        'layer': c.get('layer'), 'fp': c.get('fp'), 'bbox': c.get('bbox'),
        'pins': c.get('pins'),
    }


def outline_polys(dump):
    out = []
    for o in dump.get('outline', []):
        out.append({'layer': o.get('layer'), 'polygon': o.get('polygon')})
    return out


def main():
    a = json.load(open(sys.argv[1], encoding='utf-8'))
    b = json.load(open(sys.argv[2], encoding='utf-8'))
    ca = {c['des']: c for c in a['comps'] if c.get('des') and is_fixed(c['des'])}
    cb = {c['des']: c for c in b['comps'] if c.get('des') and is_fixed(c['des'])}
    diffs = []
    only_a = sorted(set(ca) - set(cb))
    only_b = sorted(set(cb) - set(ca))
    if only_a:
        diffs.append(f'仅阶段1存在的固定对象: {only_a}')
    if only_b:
        diffs.append(f'仅_after存在的固定对象: {only_b}')
    for des in sorted(set(ca) & set(cb)):
        if sig_comp(ca[des]) != sig_comp(cb[des]):
            diffs.append(f'固定对象 {des} 字段变动')
    oa, ob = outline_polys(a), outline_polys(b)
    if oa != ob:
        diffs.append(f'板框polygon变动: before={oa} after={ob}')
    print(f'固定对象数量: 阶段1={len(ca)} _after={len(cb)}')
    print(f'板框polygon: {"一致" if oa==ob else "变动"}')
    if diffs:
        print('固定对象核对结果: FAIL (存在变动)')
        for d in diffs[:30]:
            print('   ' + d)
        sys.exit(1)
    print('固定对象核对结果: PASS — J/LED/Q/R/RP 及板框polygon 逐项0变动')


if __name__ == '__main__':
    main()
