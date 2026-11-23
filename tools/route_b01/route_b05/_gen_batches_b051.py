#!/usr/bin/env python3
"""Collect B05-1_POOL1 nets, exclude power nets, build 6-net batches."""
import json, os, subprocess, sys, time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

WIN = 'df24e3d9-5469-4660-b86a-87d218947270'
DOC = 'dac4249e06312b35'
BASE = 'tools/route_b01/route_b05'
IGNORE = {'GND', '+5V', '+VLED'}
BATCH = 6
env = dict(os.environ)
env['MSYS_NO_PATHCONV'] = '1'

def run(args, timeout):
    r = subprocess.run(args, capture_output=True, text=True, env=env,
                       timeout=timeout, encoding='utf-8', errors='replace')
    return (r.stdout or '') + (r.stderr or ''), r.returncode

def parse_blob(t):
    dec = json.JSONDecoder()
    i = 0
    while i < len(t):
        j = t.find('{', i)
        if j < 0:
            return None
        try:
            o, _ = dec.raw_decode(t, j)
            if isinstance(o, dict) and 'result' in o:
                return o
            # keep scanning if this object isn't the response
            i = j + 1
        except Exception:
            i = j + 1
    return None

out, rc = run(['easyeda', 'pcb', 'nets', '--window', WIN, '--doc', DOC], 90)
with open(BASE + '/_b051_nets.json', 'w', encoding='utf-8') as f:
    f.write(out)
print('nets rc=', rc, 'bytes=', len(out))
obj = parse_blob(out)
if obj is None:
    print('FAILED to parse nets response'); sys.exit(2)
result = obj['result']
nets_raw = result.get('nets', [])
all_names = [n.get('net') for n in nets_raw if n.get('net')]
print('total nets:', result.get('count'), 'names:', len(all_names))
power = [n for n in all_names if n in IGNORE]
signal = [n for n in all_names if n not in IGNORE]
print('power nets found:', power)
print('signal nets to route:', len(signal))
batches = [signal[i:i+BATCH] for i in range(0, len(signal), BATCH)]
with open(BASE + '/_b051_batches.json', 'w', encoding='utf-8') as f:
    json.dump(batches, f, ensure_ascii=False, indent=2)
print('batches:', len(batches), 'sizes:', [len(b) for b in batches[:5]], '...')
# save signal net list too
with open(BASE + '/_b051_signal_nets.json', 'w', encoding='utf-8') as f:
    json.dump(signal, f, ensure_ascii=False, indent=2)
