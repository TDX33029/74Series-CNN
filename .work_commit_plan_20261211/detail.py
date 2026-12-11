import json, collections, datetime

rows = json.load(open(".work_commit_plan_20261211/scan_rows.json", encoding="utf-8"))
rows = [r for r in rows
        if not r["path"].startswith(".work_commit_plan_20261206/")
        and not r["path"].startswith(".work_commit_plan_20261211/")]
rows.sort(key=lambda r: r["mtime"])

print("=== per-day top dirs + subdirs ===")
byday = collections.defaultdict(list)
for r in rows:
    byday[datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d")].append(r)
for d in sorted(byday):
    g = byday[d]
    top = collections.Counter((r["path"].split("/")[0] if "/" in r["path"] else "(root)") for r in g).most_common(4)
    tops = ", ".join("%s:%d" % (k, v) for k, v in top)
    print(d, len(g), tops)

print()
print("=== .work_route_20261205 second-level (all days) ===")
c = collections.Counter()
sz = collections.Counter()
for r in rows:
    p = r["path"]
    if p.startswith(".work_route_20261205/"):
        parts = p.split("/")
        k = parts[1] if len(parts) > 1 else "(file)"
        c[k] += 1
        sz[k] += r["size"]
for k, v in c.most_common(30):
    print(v, "%.1f MB" % (sz[k] / 1e6), k)

print()
print("=== eda_cache_bak breakdown ===")
for bak in ["eda_cache_bak_20261208", "eda_cache_bak_20261209"]:
    g = [r for r in rows if ("/" + bak + "/") in r["path"]]
    print(bak, len(g), "%.1f MB" % (sum(r["size"] for r in g) / 1e6))
    sub = collections.Counter()
    for r in g:
        parts = r["path"].split("/")
        idx = parts.index(bak) if bak in parts else -1
        sub[parts[idx + 1] if idx >= 0 and idx + 1 < len(parts) else "(?)"] += 1
    print("  ", sub.most_common(8))

print()
print("=== non-audit files >10MB ===")
for r in sorted([r for r in rows if r["size"] > 10_000_000 and not r["path"].startswith(".work_20261128/audit_archive/")],
                key=lambda r: -r["size"]):
    print("%.1f MB" % (r["size"] / 1e6), datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d"), r["path"])

print()
print("=== cloud / Manufacture / netlists / reports / .work_newvec / .work_image / Simulation5 samples ===")
for pref in ["cloud/", "Manufacture/", "netlists/", "reports/", ".work_newvec/", ".work_image/", "Simulation5/", "Simulation4/", ".cloudsim/", ".cloud_creds/"]:
    g = [r for r in rows if r["path"].startswith(pref)]
    if not g:
        continue
    days = collections.Counter(datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d") for r in g)
    print(pref, len(g), "%.1f MB" % (sum(r["size"] for r in g) / 1e6), dict(sorted(days.items())))
    for r in g[:5]:
        print("   ", datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d"), r["path"])

print()
print("=== Dec 6-11 per-day top second-level under .work_route_20261205 ===")
for d in ["2026-12-06", "2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]:
    g = [r for r in byday.get(d, []) if r["path"].startswith(".work_route_20261205/")]
    c = collections.Counter()
    for r in g:
        parts = r["path"].split("/")
        c[parts[1] if len(parts) > 1 else "(file)"] += 1
    print(d, len(g), c.most_common(6))

print()
print("=== root files by day (sample) ===")
roots = [r for r in rows if "/" not in r["path"]]
print("root count", len(roots))
for d in sorted(set(datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d") for r in roots)):
    g = [r["path"] for r in roots if datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d") == d]
    print(d, len(g), g[:12])
