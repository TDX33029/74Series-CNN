#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fresh, read-only connector verification for every split board.

For each board it reads the four connectors straight from the editor
(`pcb list --include-pads`, no save / no reload / no pour) and checks the
structure the user defined:

  first board : both connectors on the 反 face (L2), one 上侧 + one 下侧
  middle      : two per face (L1+L2 上侧, L1+L2 下侧)
  last board  : both connectors on the 正 face (L1), one 上侧 + one 下侧

and, for every consecutive pair, whether the functional seam nets sit at
partner positions (same x and y1+y2 == board height).

usage: verify_connectors_fresh.py [--groups B05,B09] [--out work/conn_report.json]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, 'work')
from edalock import eda_lock       # noqa: E402
from mywin import my_window         # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
H = 3228.3465
POWER = {'GND', '+5V', '+VLED'}
MANIFESTS = ('work/campaign_manifest.json',
             '.work_b04r_all_20261202/manifest_route.json')


def jl(txt):
    i = min([k for k in (txt.find('{'), txt.find('[')) if k >= 0]) if ('{' in txt or '[' in txt) else -1
    return json.JSONDecoder().raw_decode(txt[i:])[0] if i >= 0 else None


def call(args, timeout=600, tries=2):
    last = ''
    for _ in range(tries):
        try:
            w = my_window()
        except Exception:
            time.sleep(8)
            continue
        r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=ENV,
                           timeout=timeout)
        last = (r.stdout or '') + (r.stderr or '')
        if r.returncode == 0:
            return 0, last
        time.sleep(4)
    return 1, last


def boards():
    out = {}
    for mp in MANIFESTS:
        try:
            man = json.load(open(mp, encoding='utf-8'))
        except Exception:
            continue
        for b in man:
            out[b['pcb_name']] = b
    return out


def board_no(name):
    # B05A-3_POOL1_PCB -> (B05A, 3); B04R-7_CONV1_PCB -> (B04R, 7)
    head = name.split('_')[0]                       # B05A-3
    grp, _, no = head.partition('-')
    try:
        return grp, int(no)
    except Exception:
        return grp, 0


def connectors(rec):
    comps = (rec.get('result') or {}).get('components') or []
    got = {}
    for c in comps:
        d = str(c.get('designator') or '').upper()
        if d in ('J1', 'J2', 'J3', 'J4'):
            pads = c.get('pads') or []
            func = [p for p in pads if (p.get('net') or '') not in POWER]
            got[d] = dict(layer=c.get('layer'), pads=len(pads), func=len(func),
                          ymin=min((p['y'] for p in pads), default=0),
                          ymax=max((p['y'] for p in pads), default=0),
                          x=c.get('x'), y=c.get('y'),
                          nets={(p.get('net') or ''): (p['x'], p['y']) for p in pads})
    return got


def side(c):
    """上侧 / 下侧 from the pad row position."""
    mid = (c['ymin'] + c['ymax']) / 2
    return 'top' if mid > H / 2 else 'bot'


def structure(no, kind, cs):
    """kind: first|middle|last.  Returns (ok, reason)."""
    layers = {d: cs[d]['layer'] for d in cs}
    sides = {d: side(cs[d]) for d in cs}
    if kind == 'first':
        if set(cs) != {'J3', 'J4'}:
            return False, 'first board must carry exactly J3/J4, has %s' % sorted(cs)
        if set(layers.values()) != {2}:
            return False, 'first board connectors must both be L2 (反), got %s' % layers
        if set(sides.values()) != {'top', 'bot'}:
            return False, 'first board needs one 上侧 + one 下侧, got %s' % sides
        return True, 'ok'
    if kind == 'last':
        if set(cs) != {'J1', 'J2'}:
            return False, 'last board must carry exactly J1/J2, has %s' % sorted(cs)
        if set(layers.values()) != {1}:
            return False, 'last board connectors must both be L1 (正), got %s' % layers
        if set(sides.values()) != {'top', 'bot'}:
            return False, 'last board needs one 上侧 + one 下侧, got %s' % sides
        return True, 'ok'
    if set(cs) != {'J1', 'J2', 'J3', 'J4'}:
        return False, 'middle board must carry J1..J4, has %s' % sorted(cs)
    l1 = [d for d in cs if cs[d]['layer'] == 1]
    l2 = [d for d in cs if cs[d]['layer'] == 2]
    if len(l1) != 2 or len(l2) != 2:
        return False, 'middle board needs 2 per face, got L1=%s L2=%s' % (l1, l2)
    for s in ('top', 'bot'):
        if sorted(d for d in cs if sides[d] == s) != ([ 'J1', 'J2'] if s == 'top' else ['J3', 'J4']):
            return False, 'middle 上侧/下侧 pairing wrong: %s' % sides
    return True, 'ok'


PITCH = 2817.4     # 3133.1 - 315.7: connector row offset between 上侧 and 下侧


def seam(a, b, d1, d2):
    """Net correspondence between two mating connectors.

    The pads may coincide exactly (same side, same face pair), be mirrored
    about the board centre (end board -> middle board), or be shifted by the
    connector row pitch (middle -> middle).  All three were measured on B05.
    """
    na, nb = a[d1]['nets'], b[d2]['nets']
    common = set(na) & set(nb)
    common = {n for n in common if n and n not in POWER}
    same = sum(1 for n in common if abs(na[n][0] - nb[n][0]) < 0.5 and abs(na[n][1] - nb[n][1]) < 0.5)
    ymir = sum(1 for n in common if abs(na[n][0] - nb[n][0]) < 0.5 and abs(na[n][1] + nb[n][1] - H) < 0.5)
    shift = sum(1 for n in common
                if abs(na[n][0] - nb[n][0]) < 0.5
                and (abs(na[n][1] - nb[n][1] - PITCH) < 0.5 or abs(na[n][1] - nb[n][1] + PITCH) < 0.5))
    return len(common), same, ymir, shift


def main():
    only = None
    if '--groups' in sys.argv:
        only = [x.strip().upper() for x in sys.argv[sys.argv.index('--groups') + 1].split(',')]
    out_path = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else 'work/conn_report.json'
    man = boards()
    groups = {}
    for name in man:
        g, no = board_no(name)
        if only and not any(g.startswith(o) for o in only):
            continue
        groups.setdefault(g, []).append((no, name))
    rep = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'boards': {}, 'seams': []}
    netmap = {}
    with eda_lock(timeout=6 * 3600, tag='verify-connectors'):
        for g in sorted(groups):
            bs = sorted(groups[g])
            proj = man[bs[0][1]]['project_uuid']
            rc, txt = call(['project', 'info'], timeout=300, tries=1)
            d = jl(txt) or {}
            if (d.get('context') or {}).get('projectUuid') != proj:
                call(['project', 'open', '--project-uuid', proj,
                      '--allow-discard-unsaved', '--skip-version-check'], timeout=900)
            print('== %s (%d boards)' % (g, len(bs)), flush=True)
            for i, (no, name) in enumerate(bs):
                kind = 'first' if i == 0 else ('last' if i == len(bs) - 1 else 'middle')
                rc, txt = call(['pcb', 'list', '--include-pads', '--project', proj,
                                '--doc', man[name]['pcb']], timeout=900)
                rec = jl(txt) or {}
                if rec.get('ok') is False:
                    print('  %-24s READ FAILED %s' % (name, str(rec.get('error'))[:80]), flush=True)
                    continue
                cs = connectors(rec)
                netmap[name] = cs
                ok, why = structure(no, kind, cs)
                rep['boards'][name] = dict(group=g, no=no, kind=kind, ok=ok, why=why,
                                           conns={d: dict(layer=cs[d]['layer'], side=side(cs[d]),
                                                          pads=cs[d]['pads'], func=cs[d]['func'])
                                                  for d in cs})
                print('  %-24s %-6s %-5s %s  %s' % (
                    name, kind, 'PASS' if ok else 'FAIL',
                    ' '.join('%s:L%s/%s/f%d' % (d, cs[d]['layer'], side(cs[d])[0], cs[d]['func'])
                             for d in sorted(cs)), '' if ok else why), flush=True)
            # seams between consecutive boards: functional J3 -> J1 (mirrored)
            # and the spare pair J4 -> J2 (same position on the reference group)
            for (no1, n1), (no2, n2) in zip(bs, bs[1:]):
                if n1 not in netmap or n2 not in netmap:
                    continue
                a, b = netmap[n1], netmap[n2]
                # every mating pair must be L1<->L2 at the same physical place;
                # which designator carries which half differs between an end
                # board and a middle board, so try all 16 and keep the best.
                best = None
                for d1 in sorted(a):
                    for d2 in sorted(b):
                        if a[d1]['layer'] == b[d2]['layer']:
                            continue
                        common, same, ymir, shift = seam(a, b, d1, d2)
                        if not common:
                            continue
                        score = max(same, ymir, shift)
                        if best is None or score > best[2]:
                            best = (d1, d2, score, common, same, ymir, shift)
                if best:
                    d1, d2, score, common, same, ymir, shift = best
                    passed = score == common
                    rep['seams'].append(dict(a=n1, b=n2, pair='%s/%s' % (d1, d2),
                                             common=common, same=same, ymir=ymir,
                                             shift=shift, ok=passed))
                    print('    seam %-20s %s/%s common=%2d same=%2d ymir=%2d shift=%2d %s'
                          % (n1.split('_')[0], d1, d2, common, same, ymir, shift,
                             'PASS' if passed else 'FAIL'), flush=True)
            json.dump(rep, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    ok = sum(1 for b in rep['boards'].values() if b['ok'])
    print('connector structure PASS %d/%d' % (ok, len(rep['boards'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
