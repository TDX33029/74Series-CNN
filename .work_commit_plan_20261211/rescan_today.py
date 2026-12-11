import subprocess, os, datetime, json

out = subprocess.check_output(["git", "ls-files", "-m", "-o", "--exclude-standard", "-z"])
files = [f.decode("utf-8", "surrogateescape") for f in out.split(b"\0") if f]

EXCLUDE_PREFIXES = [".work_20261128/audit_archive/",
                    ".work_route_20261205/eda_cache_bak_20261208/",
                    ".work_route_20261205/eda_cache_bak_20261209/",
                    ".cloud_creds/",
                    ".work_commit_plan_20261206/",
                    ".work_commit_plan_20261211/"]

def excluded(p):
    return any(p.startswith(x) for x in EXCLUDE_PREFIXES)

today = []
for f in files:
    if excluded(f):
        continue
    try:
        st = os.stat(f)
    except FileNotFoundError:
        continue
    d = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
    if d == "2026-12-11":
        today.append((st.st_mtime, f, st.st_size))

today.sort()
print("kept 2026-12-11 files now:", len(today), "%.1f MB" % (sum(s for _, _, s in today) / 1e6))
if today:
    print("earliest:", datetime.datetime.fromtimestamp(today[0][0]), today[0][1])
    print("latest:  ", datetime.datetime.fromtimestamp(today[-1][0]), today[-1][1])
    print("last 5:")
    for mt, f, s in today[-5:]:
        print("  ", datetime.datetime.fromtimestamp(mt).strftime("%Y-%m-%d %H:%M:%S"), f)

man = json.load(open(".work_commit_plan_20261211/groups_v2.json", encoding="utf-8"))
old = man["2026-12-11"]
old_set = set(old["files"])
new_set = set(f for _, f, _ in today)
print("old group count:", len(old_set), "new count:", len(new_set))
print("added since plan scan:", len(new_set - old_set))
for f in sorted(new_set - old_set)[:20]:
    print("  ADDED", f)
print("removed since plan scan:", len(old_set - new_set))
for f in sorted(old_set - new_set)[:20]:
    print("  REMOVED", f)

if today:
    man["2026-12-11"]["files"] = [f for _, f, _ in today]
    man["2026-12-11"]["count"] = len(today)
    man["2026-12-11"]["bytes"] = sum(s for _, _, s in today)
    man["2026-12-11"]["commit_date"] = datetime.datetime.fromtimestamp(today[-1][0]).strftime("%Y-%m-%d %H:%M:%S")
    man["2026-12-11"]["status"] = "READY"
json.dump(man, open(".work_commit_plan_20261211/groups_v2.json", "w", encoding="utf-8"))
print("updated 2026-12-11 group:", man["2026-12-11"]["count"], man["2026-12-11"]["commit_date"], man["2026-12-11"]["status"])

for day in sorted(man):
    v = man[day]
    print(day, v["count"], "%.1f MB" % (v["bytes"] / 1e6), v["commit_date"], v["status"])
print("groups sum:", sum(v["count"] for v in man.values()))
