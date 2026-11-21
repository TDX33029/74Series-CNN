#!/usr/bin/env python3
"""重建EDA桥接(health+openDocument)后对B08-4跑真DRC,带瞬断重试。"""
import sys, os, json, time
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(BASE, 'tools')
sys.path.insert(0, TOOLS)
from bridge_run import run  # noqa: E402

UUID = 'bee5fd029b4385d7'
B06 = os.path.join(TOOLS, 'B06_batch')
HEALTH = open(os.path.join(B06, 'health.js'), encoding='utf-8').read()
OPEN = open(os.path.join(B06, 'open_doc.js'), encoding='utf-8').read().replace('__UUID__', UUID)
DRC_JS = r"""
const TARGET='bee5fd029b4385d7';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== TARGET) return JSON.stringify({__error:'ABORT: wrong document', current: (doc&&doc.uuid)||null});
const r = await eda.pcb_Drc.check(true, false, true);
const arr = Array.isArray(r) ? r : [];
const cats = arr.map(c=>({name:c.name, n:(c.list||[]).reduce((s,sub)=>s+((sub.list?sub.list.length:0)),0)}));
const detail=[];
for(const cat of arr){
  if(String(cat.name).indexOf('Connection')>=0) continue;
    for(const s of (cat.list||[])){
    for(const it of (s.list||[])){
      detail.push({cat:cat.name, sub:s.name, raw:it});
    }
  }
}
return JSON.stringify({cats, detail});
"""
OUT = os.path.join(TOOLS, 'B08_batch', 'applied', 'B08-4_FC1_drc.txt')

def js_retry(label, code, tries=4):
    last = ''
    for i in range(1, tries + 1):
        res, err = run(code, timeout=120)
        if not err and res:
            return True, res
        last = str(err)
        print('%s try%d FAIL: %s' % (label, i, last[:160]), flush=True)
        time.sleep(6)
    return False, last

def main():
    lines = []
    ok, h = js_retry('health', HEALTH)
    lines.append('health: %s %s' % (ok, h[:200]))
    ok, o = js_retry('openDocument', OPEN)
    lines.append('openDocument: %s %s' % (ok, o[:300]))
    try:
        d = json.loads(o)
        if d.get('uuidMatch') is not True:
            lines.append('!! uuidMatch!=True, 尝试继续但需警惕')
    except Exception:
        pass
    ok, r = js_retry('drc', DRC_JS, tries=5)
    lines.append('drc_raw_ok=%s' % ok)
    if ok:
        try:
            d = json.loads(r)
            if d.get('__error'):
                lines.append('DRC ERROR: %s' % d)
                verdict = 'FAIL'
            else:
                cats = d.get('cats') or []
                for c in cats:
                    lines.append('  %s: %s' % (c['name'], c['n']))
                det = d.get('detail') or []
                lines.append('--- 违规明细(非Connection) ---')
                for x in det:
                    lines.append('  [%s/%s] raw=%s' %
                                 (x.get('cat'), x.get('sub'),
                                  json.dumps(x.get('raw'), ensure_ascii=False)[:600]))
                nonconn = [c for c in cats
                           if 'Connection' not in str(c['name']) and 'Netlist' not in str(c['name'])
                           and c['n'] > 0]
                verdict = 'PASS' if not nonconn else 'FAIL'
                lines.append('VERDICT=%s (非Connection错误类: %s)' % (verdict, [c['name'] for c in nonconn]))
        except Exception as e:
            lines.append('parse fail %s raw=%s' % (e, r[:500]))
            verdict = 'FAIL'
    else:
        verdict = 'FAIL'
        lines.append('DRC raw=%s' % r[:500])
    txt = '\n'.join(lines) + '\n'
    open(OUT, 'w', encoding='utf-8').write(txt)
    print(txt, flush=True)
    sys.exit(0 if verdict == 'PASS' else 1)

if __name__ == '__main__':
    main()
