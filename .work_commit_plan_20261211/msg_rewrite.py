import subprocess, sys

MAP = {
 "f5fa082f": "chore(sim): 沙盒 RTL 联合仿真基线快照（tb_cnn74、audit_structure、diff_netlist）",
 "1a4a3318": "chore(sim): 沙盒联合仿真第二轮：EDA 向量运行、cnn74_top 修订、B13 LUT 网表批量数据、.work_image 权重 hex",
 "a9f2d09f": "chore(sim): 沙盒联合仿真日志与顶层 RTL 修订；.work_image 更新",
 "876eab72": "chore(sim): sandbox_equiv 完整树快照（含 20261114 备份）与基线复测日志",
 "775f6b8c": "chore(placement): B04-2 转储探针、根目录芯片/无源件布局备份、verify_layout 更新",
 "f615086d": "feat(placement): final_sim_20261121 的 EDA 导出与频扫数据；摆放规范与工单表更新",
 "be781eb3": "chore(routing): route_b01 诊断转储（B02 时序与逐板 DRC 快照）",
 "e7759f8c": "chore(routing): routing_batch 运行结果与 .b11_work 自动布线批次输出 B01-B12",
 "2e874500": "chore(routing): routing_batch 在 B04-B13 各组的全量运行输出",
 "474b656d": "chore(routing): routing_batch 已应用/重试结果与残差排序分析",
 "bf8c3c6d": "feat(split): 启动 split_rebuild_20261126：清点、连接器映射、Gerber 提取；routing_batch 已应用修复",
 "eec55173": "chore(split): split_rebuild 的 B04 计划验证、修改前后快照与报告",
 "019b9e09": "chore(split): split_rebuild 几何认证、重编号与 B04R 工作区；ENGINE_BACKUP 归档",
 "0f980df7": "chore(split): split_rebuild 复核与架构分析；全工程备份压缩包；eda_drc 桥接更新",
 "a2cb55b6": "chore(split): split_rebuild 重命名/转储工具与 Simulation3 启用",
 "3488662d": "chore(sim): Simulation3 全量运行数据、ORIG_B04_PARSE 工程文件与 B01 布线工作区（b1 计划、movers）",
 "359baa5c": "chore(route): B04R 全板与 B05R 布线工作区：转储、计划、写入痕迹",
 "f8e844a5": "chore(route): B05R 布线续跑，含 work/ 修复实验与 Simulation3 运行",
 "1dde44dc": "chore(route): work/ 系统验证混合仿真与修复批次；B05R 布线续跑",
 "54117266": "chore(route): route_20261205 写板批次输出：逐板 plan-apply 分块、DRC 与存盘痕迹；cloud 任务转储",
 "f016bcd2": "chore(route): route_20261205 批次输出与 out_bak 快照；Simulation4 latest73 合并；netlists/ B05-B10 网表快照",
 "7ba5f43b": "chore(route): route_20261205 pour 与 cloud_v2 批次；Simulation5 启用（含 work_lib 数据库）",
 "69ec2314": "chore(route): route_20261205 finish/cloud_out/pour_q4/q4_power 批次；B04R5 根目录写入痕迹；reports/ 板级导出",
 "6f8a6789": "chore(route): route_20261205 bridge 全量扫描与 out_all 批次；根目录 daemon 健康痕迹",
 "4843fc7e": "chore(route): route_20261205 bridge/out_all 延续与 dumps_now 刷新；Manufacture/ 板图",
 "aae7a3ab": "chore(route): route_20261205 out_all/bridge/dumps_now 全量扫描；Simulation5 运行与 .work_newvec 向量；AGENTS.md",
 "0e0296d2": "chore(git): 忽略会话日志、EDA 缓存备份与云端凭据\n\n排除 .work_20261128/audit_archive/、.work_route_20261205/ 下两个 eda_cache_bak 快照，以及 .cloud_creds/（含私钥 xc7a75t.key）。这些文件已在 2026-12-11 的逐日分组中按路径排除；写入 .gitignore 可防止再次以未跟踪噪音出现。",
}

# 1) 导出当前分支所有 commit 的 (hash, 作者日期, 提交日期) 与 tree 关系顺序
log = subprocess.check_output(
    ["git", "log", "--format=%H|%an|%ae|%at|%cn|%ce|%ct|%P", "HEAD"],
    text=True, encoding="utf-8")
rows = [l.split("|") for l in log.strip().splitlines() if l]
print("提交总数:", len(rows))

# 2) 从根到 HEAD 逐个重建: 用 git commit-tree 复用原 tree、原作者/提交者与日期、新说明
newmap = {}  # oldhash -> newhash (仅对 MAP 内的生效，其余原样透传由父映射决定)
order = list(reversed(rows))  # 根在前
for r in order:
    oldh, an, ae, at, cn, ce, ct, parents = r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7]
    short = oldh[:8]
    newparents = []
    for p in parents.split():
        newparents.append(newmap.get(p, p))
    env_msg = MAP.get(short)
    if env_msg is None:
        newmap[oldh] = oldh
        continue
    tree = subprocess.check_output(["git", "rev-parse", oldh + "^{tree}"], text=True).strip()
    env = dict(subprocess.os.environ)
    env["GIT_AUTHOR_NAME"] = an; env["GIT_AUTHOR_EMAIL"] = ae
    env["GIT_AUTHOR_DATE"] = "@%s +0800" % at
    env["GIT_COMMITTER_NAME"] = cn; env["GIT_COMMITTER_EMAIL"] = ce
    env["GIT_COMMITTER_DATE"] = "@%s +0800" % ct
    cmd = ["git", "commit-tree", tree]
    for np_ in newparents:
        cmd += ["-p", np_]
    cmd += ["-m", env_msg]
    newh = subprocess.check_output(cmd, env=env, text=True).strip()
    newmap[oldh] = newh
    print(short, "->", newh[:8], env_msg[:40])

head_old = rows[0][0]
print("旧HEAD:", head_old[:8], "新HEAD:", newmap.get(head_old, head_old)[:8])
sys.stdout.flush()
open(".work_commit_plan_20261211/rewritemap.txt", "w", encoding="utf-8").write(
    "%s %s\n" % (head_old, newmap.get(head_old, head_old)))
print("已写入 rewritemap.txt")
