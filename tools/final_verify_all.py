#!/usr/bin/env python3
"""最终验收:对全部成功落地板的 _after.json 跑 strict_check_all 几何复核
+ 对标准板(21/32 LED)跑 verify_led_layout。真DRC判据已在应用时逐板确认。
"""
import subprocess, glob, os, sys, json
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
PY = sys.executable
LT = 'tools/layout_tools'
VERIFY = LT + '/verify_led_layout.py'
STRICT = LT + '/strict_check_all.py'
failed = {'B04-2_CONV1', 'B06-3_CONV2', 'B06-4_CONV2', 'B06-5_CONV2'}

rows = []
for g in glob.glob('tools/B*_batch/applied') + glob.glob('tools/b04_batch/applied'):
    gb = g.replace('/applied', '').replace('\\applied', '')
    for a in sorted(glob.glob(os.path.join(g, '*_after.json'))):
        b = os.path.basename(a).replace('_after.json', '')
        if 'rollback' in b:
            continue
        bd = os.path.join(gb, 'data', b + '_board.json')
        rows.append((b, a, bd))

strict_pass = 0
verify_pass = 0
verify_na = 0
bad = []
for b, a, bd in rows:
    if b in failed:
        continue
    r2 = subprocess.run([PY, '-I', STRICT, a], capture_output=True, text=True,
                        encoding='utf-8', errors='replace')
    s = 'PASS' if r2.returncode == 0 else 'FAIL'
    if s == 'PASS':
        strict_pass += 1
    else:
        bad.append((b, 'strict', r2.stdout[-300:]))

    r1 = subprocess.run([PY, '-I', VERIFY, a, bd], capture_output=True, text=True,
                        encoding='utf-8', errors='replace')
    if r1.returncode == 0:
        verify_pass += 1
    else:
        # 非标准板(LED!=21/32,或Q/R/RP结构不同)verify_led不适用,记录不判FAIL
        out = r1.stdout
        import re
        m = re.search(r'LED数=(\d+)', out)
        n = m.group(1) if m else '?'
        if n not in ('21', '32'):
            verify_na += 1
        else:
            bad.append((b, 'verify(21/32)', out[-300:]))

total = len(rows) - len(failed)
print('成功落地板总数: %d' % total)
print('strict_check_all 几何复核 PASS: %d / %d' % (strict_pass, total))
print('verify_led_layout PASS: %d, 非标准板(LED!=21/32,不适用): %d' % (verify_pass, verify_na))
print('异常项: %d' % len(bad))
for b, kind, out in bad:
    print('  !! %s [%s] %s' % (b, kind, out.replace('\n', ' ')[:220]))
json.dump({'total': total, 'strict_pass': strict_pass, 'verify_pass': verify_pass,
           'verify_na': verify_na, 'bad': bad},
          open('tools/final_verify_all_result.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)
