#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""实时监控 plan-apply 写入进度（显式输出，避免「卡不卡死都不知道」）。

每 30 秒打印一次 track/via 计数与增量；连续 N 次无增量则告警。
"""
import subprocess, sys, time, json, os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WIN = '4287c563-a69b-4160-ae03-fbef7f914ef2'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def count(kind):
    try:
        p = subprocess.run(['easyeda', 'pcb', kind, '--window', WIN],
                           capture_output=True, text=True, timeout=180,
                           env=ENV, encoding='utf-8', errors='replace')
        out = (p.stdout or '') + (p.stderr or '')
        d = json.loads(out[out.index('{'):out.rindex('}') + 1])
        return d.get('result', d).get('count')
    except Exception as e:
        return 'ERR:%s' % str(e)[:40]


t0 = time.time()
prev_t, prev_v = None, None
stall = 0
while True:
    t = count('track-list')
    v = count('via-list')
    el = time.time() - t0
    dt = (t - prev_t) if isinstance(t, int) and isinstance(prev_t, int) else '-'
    print('[%6.0fs] tracks=%-6s vias=%-5s dTracks=%s' % (el, t, v, dt), flush=True)
    if isinstance(t, int) and isinstance(prev_t, int) and t == prev_t:
        stall += 1
        if stall >= 8:
            print('[WARN] 连续 %d 次无增量（约 4 分钟）—— 可能已停滞' % stall, flush=True)
            stall = 0
    else:
        stall = 0
    prev_t, prev_v = t, v
    time.sleep(30)
