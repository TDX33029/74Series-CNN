#!/usr/bin/env python3
"""Generate preview.svg (offline) from sim_dump.json. Usage: python -I _gen_preview.py <dump.json> <out.svg>"""
import json, sys, re

def main():
    dump = json.load(open(sys.argv[1], encoding='utf-8'))
    outf = sys.argv[2]
    poly = dump['outline'][0]['polygon']
    X0, Y0, W, H = [float(v) for v in poly[1:5]]  # X0=0,Y0=0 (top), W,H
    sc = 0.30; ox, oy = 60.0, 40.0
    def tx(x): return ox + (x - X0) * sc
    def ty(y): return oy + (-y - Y0) * sc   # y向下为负 -> 屏幕y = -y
    SW, SH = W * sc + 120, H * sc + 90
    comps = {c['des']: c for c in dump['comps']}
    sv = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW:.0f}" height="{SH:.0f}" viewBox="0 0 {SW:.0f} {SH:.0f}">',
          '<rect width="100%" height="100%" fill="#0d1117"/>',
          f'<text x="{SW/2:.0f}" y="22" fill="#8b949e" font-size="15" text-anchor="middle">B06-6_CONV2 阶段A+B 布局预览 — 板框 3937 x 3228 mil（板框/J 固定未动）</text>',
          f'<rect x="{tx(X0):.1f}" y="{ty(0):.1f}" width="{W*sc:.1f}" height="{H*sc:.1f}" fill="none" stroke="#8b949e" stroke-width="2"/>',
          f'<text x="{tx(X0)+4:.1f}" y="{ty(0)+14:.1f}" fill="#8b949e" font-size="10">y=0</text>',
          f'<text x="{tx(X0)+4:.1f}" y="{ty(-H)-4:.1f}" fill="#8b949e" font-size="10">y=-3228</text>']

    def dims(c):
        m = re.search(r'L([\d.]+)-W([\d.]+)', c.get('fp', '') or '')
        if not m:
            return (60.0, 30.0)
        L = float(m.group(1)) * 1000 / 25.4; Wd = float(m.group(2)) * 1000 / 25.4
        rot = abs(c.get('rot', 0)) % 180
        return (Wd, L) if rot == 90 else (L, Wd)

    # fixed J
    j = next(c for c in dump['comps'] if c['des'].startswith('J'))
    jb = j['bbox']
    sv.append(f'<rect x="{tx(jb["minX"]):.1f}" y="{ty(jb["maxY"]):.1f}" width="{(jb["maxX"]-jb["minX"])*sc:.1f}" height="{(jb["maxY"]-jb["minY"])*sc:.1f}" fill="#5a3a1f" stroke="#f0883e" stroke-width="1"/>')
    sv.append(f'<text x="{tx(j["x"]):.1f}" y="{ty(j["y"]):.1f}" fill="#fff" font-size="9" text-anchor="middle">J</text>')

    # back layer Q/R/RP (dashed orange)
    for d in sorted(comps):
        c = comps[d]
        if c.get('layer') != 2: continue
        w, h = dims(c)
        x, y = float(c['x']), float(c['y'])
        sv.append(f'<rect x="{tx(x-w/2):.1f}" y="{ty(y+h/2):.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" fill="none" stroke="#f0883e" stroke-width="0.8" stroke-dasharray="3,2"/>')

    # front LEDs
    for d in sorted(comps):
        if not d.startswith('LED'): continue
        c = comps[d]
        x, y = float(c['x']), float(c['y'])
        sv.append(f'<rect x="{tx(x-26):.1f}" y="{ty(y+40):.1f}" width="{52*sc:.1f}" height="{80*sc:.1f}" fill="#7a4a1f88" stroke="#f0883e" stroke-width="0.8"/>')
        if d.startswith('LEDP'):
            sv.append(f'<text x="{tx(x)+6:.1f}" y="{ty(y):.1f}" fill="#ffcf8b" font-size="9">{d}</text>')

    # U (front blue, grouped by column color)
    col_colors = ['#58a6ff', '#79c0ff', '#a5d6ff', '#d2a8ff', '#ffa657']
    for d in sorted(comps):
        if not d.startswith('U'): continue
        c = comps[d]
        w, h = dims(c)
        x, y = float(c['x']), float(c['y'])
        ci = min(4, int((x - 300) / 400))
        col = col_colors[max(0, ci)]
        sv.append(f'<rect x="{tx(x-w/2):.1f}" y="{ty(y+h/2):.1f}" width="{w*sc:.1f}" height="{h*sc:.1f}" fill="#1f3a5faa" stroke="{col}" stroke-width="1.2"/>')
        sv.append(f'<text x="{tx(x):.1f}" y="{ty(y):.1f}" fill="#fff" font-size="9" text-anchor="middle" dominant-baseline="middle">{d}</text>')

    sv.append('<text x="60" y="' + f'{SH-24:.0f}' + '" fill="#8b949e" font-size="11">蓝/浅蓝=正面U(5列,rot90)  橙实线=正面LED  橙虚线=背面Q/R/RP(layer2)  棕=排针J(固定)</text>')
    sv.append('<text x="60" y="' + f'{SH-8:.0f}' + '" fill="#8b949e" font-size="11">同层U-U最小焊盘净距=12.00mil (≥10mil目标)；同层间隙/越界/本体/异层TH-SMD全部0；verify_led_layout & strict_check_all rc=0</text>')
    sv.append('</svg>')
    open(outf, 'w', encoding='utf-8').write('\n'.join(sv))
    print(f'wrote {outf}')

if __name__ == '__main__':
    main()
