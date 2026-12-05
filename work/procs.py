#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""列出当前在跑的布线/写板进程，标出「同一块板被两个进程重复布」。"""
import collections
import json
import os
import subprocess

BS = chr(92)
PS = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
      "Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress")


def main():
    r = subprocess.run(['powershell', '-NoProfile', '-Command', PS],
                       capture_output=True, text=True)
    d = json.loads(r.stdout or '[]')
    if isinstance(d, dict):
        d = [d]
    seen = collections.Counter()
    for x in d:
        c = (x.get('CommandLine') or '')
        if 'route_board.py' not in c:
            continue
        parts = c.split()
        b = '?'
        out = '?'
        for i, p in enumerate(parts):
            q = p.replace(BS, '/')
            if q.endswith('.json') and 'dumps' in q:
                b = os.path.basename(q)[:-5]
            if q.endswith('out') or q.endswith('out_v2') or q.endswith('out_v3'):
                if os.path.isdir(q):
                    out = os.path.basename(q.rstrip('/'))
        seen[b] += 1
        print(x['ProcessId'], '%-18s' % b, out)
    dup = [k for k, v in seen.items() if v > 1]
    print('重复布同一块板：', dup or '无')


if __name__ == '__main__':
    main()
