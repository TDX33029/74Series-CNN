import subprocess, os, collections, datetime, json
out = subprocess.check_output(["git","ls-files","-m","-o","--exclude-standard","-z"])
files = [f.decode('utf-8','surrogateescape') for f in out.split(b'\0') if f]
print("total", len(files))
now = datetime.datetime.now().timestamp()
cutoff6 = now - 182.5*86400
bymonth = collections.Counter(); bytop = collections.Counter(); byext = collections.Counter()
sz_by_month = collections.Counter(); missing=0
rows=[]
for f in files:
    try:
        st = os.stat(f)
    except FileNotFoundError:
        missing+=1; continue
    mt = st.st_mtime
    dt = datetime.datetime.fromtimestamp(mt)
    key = "<6mo_ago" if mt < cutoff6 else dt.strftime("%Y-%m")
    bymonth[key]+=1; sz_by_month[key]+=st.st_size
    top = f.split('/')[0] if '/' in f else '(root)'
    bytop[top]+=1
    ext = os.path.splitext(f)[1].lower() or '(none)'
    byext[ext]+=1
    rows.append((mt, f, st.st_size))
print("missing", missing)
print("cutoff6m", datetime.datetime.fromtimestamp(cutoff6))
print("--- by month (count, MB) ---")
for k in sorted(bymonth):
    print(k, bymonth[k], round(sz_by_month[k]/1e6,1))
print("--- by top dir ---")
for k,v in bytop.most_common(50):
    print(v, k)
print("--- by ext ---")
for k,v in byext.most_common(30):
    print(v, k)
rows.sort()
print("--- oldest 10 ---")
for mt,f,s in rows[:10]: print(datetime.datetime.fromtimestamp(mt).isoformat(), s, f)
print("--- newest 10 ---")
for mt,f,s in rows[-10:]: print(datetime.datetime.fromtimestamp(mt).isoformat(), s, f)
# per-day counts for recent
byday = collections.Counter()
for mt,f,s in rows:
    byday[datetime.datetime.fromtimestamp(mt).strftime("%Y-%m-%d")]+=1
print("distinct days", len(byday))
for k in sorted(byday)[-40:]:
    print(k, byday[k])
with open(".work_commit_plan_20261206/scan_rows.json","w",encoding="utf-8") as fh:
    json.dump([{"mtime":mt,"path":f,"size":s} for mt,f,s in rows], fh)
