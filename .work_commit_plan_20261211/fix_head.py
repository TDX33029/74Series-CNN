import subprocess

# HEAD d2336459 的唯一父链已重建为 9712b527；需在该链上重建 HEAD 本身（原说明已是中文，保持不变）
old = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip()
info = subprocess.check_output(
    ["git", "log", "-1", "--format=%an|%ae|%at|%cn|%ce|%ct|%P|%B", "HEAD"],
    text=True, encoding="utf-8")
an, ae, at, cn, ce, ct, parents, msg = info.split("|", 7)
print("旧HEAD:", old[:8], "tree:", tree[:8])
print("作者:", an, ae, at, "| 提交者:", cn, ce, ct)
print("父提交(旧):", parents[:60])
print("说明首行:", msg.splitlines()[0][:60])

# 新父 = 已重建链顶端 9712b527
newparent = "9712b527606184b506be7d79326b88e643ec5cab"
env = dict(subprocess.os.environ)
env["GIT_AUTHOR_NAME"] = an; env["GIT_AUTHOR_EMAIL"] = ae
env["GIT_AUTHOR_DATE"] = "@%s +0800" % at
env["GIT_COMMITTER_NAME"] = cn; env["GIT_COMMITTER_EMAIL"] = ce
env["GIT_COMMITTER_DATE"] = "@%s +0800" % ct
newh = subprocess.check_output(
    ["git", "commit-tree", tree, "-p", newparent, "-m", msg.strip()],
    env=env, text=True).strip()
print("新HEAD:", newh[:8])

subprocess.check_call(["git", "update-ref", "refs/heads/main", newh])
print("已更新 main ->", newh[:8])
open(".work_commit_plan_20261211/newhead.txt", "w").write(newh + "\n")
