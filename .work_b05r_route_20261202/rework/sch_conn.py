#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read the schematic connectivity IR of one page (strips CLI progress lines)."""
import json, os, subprocess, sys

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def get(proj, page, win=None):
    cmd = ['easyeda', 'sch', 'connectivity', '--project', proj, '--doc', page]
    if win:
        cmd += ['--window', win]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=ENV, timeout=600)
    s = r.stdout or ''
    i = s.find('{')
    if i < 0:
        raise RuntimeError('no json: ' + (s + r.stderr)[-300:])
    return json.JSONDecoder().raw_decode(s[i:])[0]


if __name__ == '__main__':
    d = get(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    netname = {n['id']: n['name'] for n in d['nets']}
    byc = {c['ref']: c['id'] for c in d['components']}
    for (cid, pin), n in sorted(((c['componentId'], c['pinNumber']), netname.get(c.get('netId')))
                                for c in d['connections']):
        ref = next((r for r, i in byc.items() if i == cid), cid)
        if ref in ('J1', 'J2', 'J3', 'J4') and int(pin) >= int(sys.argv[4] if len(sys.argv) > 4 else 40):
            print(f'  {ref}.{pin} -> {n}')
