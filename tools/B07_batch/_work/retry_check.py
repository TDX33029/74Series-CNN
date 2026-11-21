import json, sys, time, subprocess, os

uuid = sys.argv[1]
target = sys.argv[2]  # path to write the (overwrite) board json on each retry
work = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(os.path.dirname(work)))  # project root
target = os.path.abspath(target)

def kind(des):
    if des.startswith('LED'): return 'LED'
    if des.startswith('RP'): return 'RP'
    if des.startswith('U'): return 'U'
    if des.startswith('Q'): return 'Q'
    if des.startswith('R'): return 'R'
    if des.startswith('J'): return 'J'
    return 'OTHER'

def inside(c):
    return 0 <= c['x'] <= 3937 and -3228 <= c['y'] <= 0

def check(path):
    d = json.load(open(path, encoding='utf-8'))
    cs = d['comps']
    ints = {}
    for k in ['U','LED','Q','R']:
        allc = [c for c in cs if kind(c['des'])==k]
        ins = [c for c in allc if inside(c)]
        ints[k] = f"{len(ins)}/{len(allc)}"
    return d['doc']['uuid'], ints

for attempt in range(1,4):
    print(f"--- retry {attempt}/3: sleep 30s then re-export ---", flush=True)
    time.sleep(30)
    r = subprocess.run([sys.executable, '-I', os.path.join(root,'tools','layout_tools','export_board.py'),
                        uuid, target], capture_output=True, text=True, encoding='utf-8')
    print('export:', r.stdout.strip(), r.stderr.strip(), flush=True)
    try:
        u, ints = check(target)
        print(f"result uuid={u} internal={json.dumps(ints,ensure_ascii=False)}", flush=True)
    except Exception as e:
        print('check error:', e, flush=True)
