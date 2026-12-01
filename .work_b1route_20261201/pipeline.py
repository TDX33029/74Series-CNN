#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 落盘流水线（单进程串行，避免 staleRisk 交错）。

严格顺序：
  1. rip-up 清线
  2. save
  3. 关闭并重开 PCB 文档（彻底刷新引擎状态）
  4. plan-apply 写入
  5. save
  6. 关闭并重开
  7. 复核 track/via 数量
"""
import subprocess, json, sys, time, os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WIN = '4287c563-a69b-4160-ae03-fbef7f914ef2'
DOC = 'e24a9142b0f38e03'
PROJ = 'f915e75a7ef6476a9362d994bfcd2727'
PLAN = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_apply_v21.json'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def run(args, timeout=900, label=''):
    cmd = ['easyeda'] + args
    print(f'\n=== {label} ===', flush=True)
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=ENV,
                           encoding='utf-8', errors='replace')
        out = (p.stdout or '') + (p.stderr or '')
        print('rc=%s  %.1fs' % (p.returncode, time.time() - t0), flush=True)
        print(out[-1500:], flush=True)
        return out
    except subprocess.TimeoutExpired:
        print('TIMEOUT after %ss' % timeout, flush=True)
        return ''


def reopen():
    run(['project', 'open', '--project-uuid', PROJ, '--window', WIN,
         '--allow-discard-unsaved', '--skip-version-check'], 600, 'project open')
    run(['doc', 'open', DOC, '--window', WIN], 600, 'doc open')


def count(kind):
    out = run(['pcb', kind, '--window', WIN], 300, f'{kind} count')
    try:
        d = json.loads(out[out.index('{'):out.rindex('}') + 1])
        return d['result']['count']
    except Exception:
        return None


print('=== step 1: rip-up ===', flush=True)
run(['pcb', 'rip-up', '--window', WIN], 600, 'rip-up')

print('\n=== step 2: save ===', flush=True)
run(['pcb', 'save', '--window', WIN], 300, 'save')

print('\n=== step 3: reopen ===', flush=True)
reopen()
print('tracks after reopen:', count('track-list'), flush=True)

print('\n=== step 4: plan-apply ===', flush=True)
out = run(['pcb', 'plan-apply', '--window', WIN, '--plan', PLAN,
           '--layer-map', '0=1,1=2,2=15,3=16,4=17,5=18',
           '--project-uuid', PROJ, '--passes', '3'], 3000, 'plan-apply')

print('\n=== step 5: save ===', flush=True)
run(['pcb', 'save', '--window', WIN], 300, 'save')

print('\n=== step 6: reopen ===', flush=True)
reopen()

print('\n=== step 7: verify ===', flush=True)
print('tracks:', count('track-list'), flush=True)
print('vias:', count('via-list'), flush=True)
