#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fresh, read-only connector audit of every split board (all groups).

Reads each board's four connectors straight from the editor
(`pcb list --include-pads`, never save/reload/pour) and judges:

  structure  first board : J3+J4, both L2 (反), one 上侧 one 下侧
             middle      : J1..J4, two per face, J1/J2 上侧, J3/J4 下侧
             last board  : J1+J2, both L1 (正), one 上侧 one 下侧
  seam       down-side functional connector of board N vs up-side functional
             connector of board N+1: same 50 nets (and how many sit at a
             partner position: same / mirrored about the board centre / shifted
             by the connector row pitch 2817.4)

usage: conn_audit_all.py [--groups B05,B09] [--out work/conn_audit.json]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, 'work')
from edalock import eda_lock       # noqa: E402
from mywin import my_window         # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
H, PITCH = 3228.3465, 2817.4
POWER = {'GND', '+5V', '+VLED'}
PROJECTS = {
    'B04R': ('f915e75a7ef6476a9362d994bfcd2727', 'CONV1'),
    'B05A': ('2a6c04d9a5634c1a9af943051daac1b3', 'POOL1'),
    'B07A': ('78a055e2e4a14292a593ca57aec5a066', 'POOL2'),
    'B08A': ('197637d5cdfa4d5cbfd230d61ead03b7', 'FC1'),
    'B09A': ('dd45b3642e5d47e3ac763f4cfff3b711', 'FC2'),
    'B10A': ('5e8116b7091c4a7cbbeb685238d0ff3b', 'ARGMAX'),
}


def jl(txt):
    idx = [k for k in (txt.find('{'), txt.find('[')) if k >= 0]
    if not idx:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[min(idx):])[0]
    except Exception:
        return None


def call(args, timeout=900, tries=2):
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


def doc_list():
    rc, txt = call(['doc', 'ls'], timeout=300, tries=2)
    rows = []
    for line in txt.splitlines():
        parts = line.replace('★', ' ').split()
        if len(parts) >= 3 and parts[0] in ('pcb', 'schematic'):
            rows.append((parts[0], parts[1], parts[2]))
    return rows


def conns(rec):
    out = {}
    for c in (rec.get('result') or {}).get('components') or []:
        d = str(c.get('designator') or '').upper()
        if d in ('J1', 'J2', 'J3', 'J4'):
            pads = c.get('pads') or []
            nets = {p.get('net'): (p['x'], p['y'])
                    for p in pads if (p.get('net') or '') not in POWER}
            out[d] = dict(layer=c.get('layer'), pads=len(pads), func=len(nets),
                          ymin=min(p['y'] for p in pads), ymax=max(p['y'] for p in pads),
                          nets=nets)
    return out


def side(c):
    return 'top' if (c['ymin'] + c['ymax']) / 2 > H / 2 else 'bot'


def judge(kind, cs):
    L = {d: cs[d]['layer'] for d in cs}
    S = {d: side(cs[d]) for d in cs}
    if kind == 'first':
        if set(cs) != {'J3', 'J4'}:
            return False, 'expect J3/J4 got %s' % sorted(cs)
        if set(L.values()) != {2}:
            return False, 'both must be L2, got %s' % L
        if sorted(S.values()) != ['bot', 'top']:
            return False, 'need 上+下, got %s' % S
        return True, ''
    if kind == 'last':
        if set(cs) != {'J1', 'J2'}:
            return False, 'expect J1/J2 got %s' % sorted(cs)
        if set(L.values()) != {1}:
            return False, 'both must be L1, got %s' % L
        if sorted(S.values()) != ['bot', 'top']:
            return False, 'need 上+下, got %s' % S
        return True, ''
    if set(cs) != {'J1', 'J2', 'J3', 'J4'}:
        return False, 'expect J1..J4 got %s' % sorted(cs)
    if sum(1 for d in L if L[d] == 1) != 2 or sum(1 for d in L if L[d] == 2) != 2:
        return False, 'need 2 per face, got %s' % L
    if sorted(d for d in S if S[d] == 'top') != ['J1', 'J2'] or \
       sorted(d for d in S if S[d] == 'bot') != ['J3', 'J4']:
        return False, 'upper/lower pairing wrong: %s' % S
    return True, ''


def main():
    only = None
    if '--groups' in sys.argv:
        only = [x.strip().upper() for x in sys.argv[sys.argv.index('--groups') + 1].split(',')]
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else 'work/conn_audit.json'
    rep = {'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'groups': {}, 'seams': []}
    with eda_lock(timeout=6 * 3600, tag='conn-audit'):
        for g, (uuid, sub) in PROJECTS.items():
            if only and g not in only:
                continue
            call(['project', 'open', '--project-uuid', uuid,
                  '--allow-discard-unsaved', '--skip-version-check'], timeout=900)
            rc, txt = call(['doc', 'ls'], timeout=300)
            docs = [(n, u) for t, n, u in doc_list() if t == 'pcb' and ('%s-' % g) in n]
            docs.sort(key=lambda x: int(''.join(ch for ch in x[0].split('-')[1].split('_')[0]
                                                if ch.isdigit()) or 0))
            rep['groups'][g] = {'boards': [], 'docs': [d[0] for d in docs]}
            print('== %s: %d boards' % (g, len(docs)), flush=True)
            maps = {}
            for i, (name, duuid) in enumerate(docs):
                kind = 'first' if i == 0 else ('last' if i == len(docs) - 1 else 'middle')
                rc, txt = call(['pcb', 'list', '--include-pads', '--project', uuid,
                                '--doc', duuid], timeout=900)
                rec = jl(txt) or {}
                if rec.get('ok') is False:
                    print('  %-24s READ-FAIL %s' % (name, str(rec.get('error'))[:60]), flush=True)
                    continue
                cs = conns(rec)
                ok, why = judge(kind, cs)
                maps[name] = cs
                rep['groups'][g]['boards'].append(dict(
                    name=name, kind=kind, ok=ok, why=why,
                    conns={d: dict(layer=cs[d]['layer'], side=side(cs[d]), func=cs[d]['func'])
                           for d in sorted(cs)}))
                print('  %-26s %-6s %-4s %s %s' % (
                    name, kind, 'PASS' if ok else 'FAIL',
                    ' '.join('%s:L%s/%s/f%d' % (d, cs[d]['layer'], side(cs[d])[0], cs[d]['func'])
                             for d in sorted(cs)), '' if ok else why), flush=True)
                # seam to the previous board (down-side func of prev -> up-side func of this)
                if i > 0:
                    prev = docs[i - 1][0]
                    if prev in maps:
                        a, b = maps[prev], cs
                        down = [d for d in a if side(a[d]) == 'bot']
                        up = [d for d in b if side(b[d]) == 'top']
                        best = None
                        for d1 in down:
                            for d2 in up:
                                na, nb = a[d1]['nets'], b[d2]['nets']
                                common = set(na) & set(nb)
                                if not common:
                                    continue
                                same = sum(1 for n in common if abs(na[n][0] - nb[n][0]) < .5
                                           and abs(na[n][1] - nb[n][1]) < .5)
                                ymir = sum(1 for n in common if abs(na[n][0] - nb[n][0]) < .5
                                           and abs(na[n][1] + nb[n][1] - H) < .5)
                                shift = sum(1 for n in common if abs(na[n][0] - nb[n][0]) < .5
                                            and abs(abs(na[n][1] - nb[n][1]) - PITCH) < .5)
                                if best is None or len(common) > best[2]:
                                    best = (d1, d2, len(common), same, ymir, shift)
                        if best:
                            rec2 = dict(a=prev, b=name, pair='%s/%s' % (best[0], best[1]),
                                        common=best[2], same=best[3], ymir=best[4],
                                        shift=best[5], ok=best[2] >= 45)
                            rep['seams'].append(rec2)
                            print('    seam %-20s %s/%s nets=%d pos(same=%d ymir=%d shift=%d)'
                                  % (prev.split('_')[0], best[0], best[1], best[2],
                                     best[3], best[4], best[5]), flush=True)
            with open(out, 'w', encoding='utf-8') as fh:
                json.dump(rep, fh, ensure_ascii=False, indent=1)
    okn = sum(1 for g in rep['groups'].values() for b in g['boards'] if b['ok'])
    tot = sum(len(g['boards']) for g in rep['groups'].values())
    print('STRUCTURE PASS %d/%d' % (okn, tot))
    return 0


if __name__ == '__main__':
    sys.exit(main())
