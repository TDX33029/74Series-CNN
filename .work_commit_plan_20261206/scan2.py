import json, collections, datetime, os
rows = json.load(open(".work_commit_plan_20261206/scan_rows.json",encoding="utf-8"))
rows.sort(key=lambda r: r["mtime"])
# largest files
print("--- largest 30 files ---")
for r in sorted(rows, key=lambda r: -r["size"])[:30]:
    print(round(r["size"]/1e6,2),"MB", r["path"])
gt100 = [r for r in rows if r["size"]>100_000_000]
print("files >100MB:", len(gt100), "total MB", round(sum(r["size"] for r in gt100)/1e6,1))
gt10 = [r for r in rows if r["size"]>10_000_000]
print("files >10MB:", len(gt10))
# gaps > 30 min between consecutive files => natural session boundaries
print("--- gaps > 60 min between successive mtimes ---")
prev = rows[0]["mtime"]
for r in rows[1:]:
    gap_h = (r["mtime"]-prev)/3600
    if gap_h > 1.0:
        print(f"gap {gap_h:.1f}h  {datetime.datetime.fromtimestamp(prev)} -> {datetime.datetime.fromtimestamp(r['mtime'])}  next={r['path']}")
    prev = r["mtime"]
# per-day per-topdir
print("--- by day x topdir (top 3 per day) ---")
byday = collections.defaultdict(collections.Counter)
for r in rows:
    d = datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d")
    top = r["path"].split('/')[0] if '/' in r["path"] else '(root)'
    byday[d][top]+=1
for d in sorted(byday):
    print(d, byday[d].most_common(3), "total", sum(byday[d].values()))
# modified tracked files mtimes
for p in ["BOARD_PROCESS_ORDER.json","CHIP_PLACEMENT_SPEC.md","SUBAGENT_PROMPT_TEMPLATE.md","tools/eda_drc.py","tools/verify_layout.py"]:
    st=os.stat(p); print("TRACKED-MOD", datetime.datetime.fromtimestamp(st.st_mtime), p)
