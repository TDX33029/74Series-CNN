#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按命令行筛选 python 进程，打印 PID + 启动时间；支持 --kill-old 保留每块板最新启动的那个。"""
import collections
import json
import os
import subprocess
import sys

BS = chr(92)
PS = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
      "Select-Object ProcessId,CreationDate,CommandLine | ConvertTo-Json -Compress")


def load():
    r = subprocess.run(['powershell', '-NoProfile', '-Command', PS],
                       capture_output=True, text=True)
    d = json.loads(r.stdout or '[]')
    if isinstance(d, dict):
        d = [d]
    return d


def board_of(c):
    for p in c.split():
        q = p.replace(BS, '/')
        if q.endswith('.json') and 'dumps' in q:
            return os.path.basename(q)[:-5]
    return None


def main():
    kill = '--kill-dup' in sys.argv
    rows = []
    for x in load():
        c = (x.get('CommandLine') or '')
        if 'route_board.py' not in c:
            continue
        rows.append((board_of(c) or '?', x['ProcessId'], str(x.get('CreationDate'))))
    grp = collections.defaultdict(list)
    for b, pid, t in rows:
        grp[b].append((t, pid))
    for b, v in sorted(grp.items()):
        v.sort()
        print('%-18s %s' % (b, ' '.join('%s(pid %d)' % (t[:19], p) for t, p in v)))
        if kill and len(v) > 1:
            for t, p in v[1:]:                 # 保留最早启动的那个（进度最多）
                subprocess.run(['taskkill', '/T', '/F', '/PID', str(p)],
                               capture_output=True)
                print('   已杀 pid', p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
