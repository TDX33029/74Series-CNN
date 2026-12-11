import subprocess, os, collections, datetime, json

out = subprocess.check_output(["git", "ls-files", "-m", "-o", "--exclude-standard", "-z"])
files = [f.decode("utf-8", "surrogateescape") for f in out.split(b"\0") if f]
print("total", len(files))

now = datetime.datetime.now().timestamp()
cutoff6 = now - 182.5 * 86400
print("now", datetime.datetime.fromtimestamp(now))
print("cutoff6m", datetime.datetime.fromtimestamp(cutoff6))

bymonth = collections.Counter()
bytop = collections.Counter()
byext = collections.Counter()
sz_by_month = collections.Counter()
missing = 0
rows = []
for f in files:
    try:
        st = os.stat(f)
    except FileNotFoundError:
        missing += 1
        continue
    mt = st.st_mtime
    dt = datetime.datetime.fromtimestamp(mt)
    key = "<6mo_ago" if mt < cutoff6 else dt.strftime("%Y-%m")
    bymonth[key] += 1
    sz_by_month[key] += st.st_size
    top = f.split("/")[0] if "/" in f else "(root)"
    bytop[top] += 1
    ext = os.path.splitext(f)[1].lower() or "(none)"
    byext[ext] += 1
    rows.append((mt, f, st.st_size))

print("missing", missing)
print("--- by month (count, MB) ---")
for k in sorted(bymonth):
    print(k, bymonth[k], round(sz_by_month[k] / 1e6, 1))
print("--- by top dir ---")
for k, v in bytop.most_common(50):
    print(v, k)
print("--- by ext ---")
for k, v in byext.most_common(30):
    print(v, k)

rows.sort()
print("--- oldest 10 ---")
for mt, f, s in rows[:10]:
    print(datetime.datetime.fromtimestamp(mt).isoformat(), s, f)
print("--- newest 10 ---")
for mt, f, s in rows[-10:]:
    print(datetime.datetime.fromtimestamp(mt).isoformat(), s, f)

byday = collections.Counter()
for mt, f, s in rows:
    byday[datetime.datetime.fromtimestamp(mt).strftime("%Y-%m-%d")] += 1
print("distinct days", len(byday))
for k in sorted(byday):
    print(k, byday[k])

print("--- largest 30 files ---")
for mt, f, s in sorted(rows, key=lambda r: -r[2])[:30]:
    print(round(s / 1e6, 2), "MB", f)
gt100 = [r for r in rows if r[2] > 100_000_000]
print("files >100MB:", len(gt100), "total MB", round(sum(r[2] for r in gt100) / 1e6, 1))
for mt, f, s in gt100:
    print(" GT100", round(s / 1e6, 1), datetime.datetime.fromtimestamp(mt).strftime("%Y-%m-%d"), f)
gt10 = [r for r in rows if r[2] > 10_000_000]
print("files >10MB:", len(gt10))

for p in ["BOARD_PROCESS_ORDER.json", "CHIP_PLACEMENT_SPEC.md", "SUBAGENT_PROMPT_TEMPLATE.md",
          "tools/eda_drc.py", "tools/verify_layout.py"]:
    st = os.stat(p)
    print("TRACKED-MOD", datetime.datetime.fromtimestamp(st.st_mtime), p)

# audit_archive check
audit = [r for r in rows if r[1].startswith(".work_20261128/audit_archive/")]
print("audit_archive files:", len(audit), "MB", round(sum(r[2] for r in audit) / 1e6, 1))
for mt, f, s in sorted(audit, key=lambda r: r[1]):
    print(" AUDIT", round(s / 1e6, 1), "MB", datetime.datetime.fromtimestamp(mt).strftime("%Y-%m-%d %H:%M"), f)

with open(".work_commit_plan_20261211/scan_rows.json", "w", encoding="utf-8") as fh:
    json.dump([{"mtime": mt, "path": f, "size": s} for mt, f, s in rows], fh)
print("WROTE scan_rows.json")
