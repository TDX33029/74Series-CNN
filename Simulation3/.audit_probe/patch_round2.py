# -*- coding: utf-8 -*-
import io

p = r"D:/Document/tempPrj/74Series-CNN/Simulation3/verification_20261201/AUDIT_REVIEW_ROUND2_RESPONSE.md"
s = io.open(p, encoding="utf-8").read()
orig = s

# 1) 顶部汇总表
s = s.replace(
    "| **§三：唯一 J4-only 真实网是 B07A-1 J4.11 = RESET_N（单成员）** | ❌ **不认可**（见 §三） | 该网在联合模型里 **127 个成员** |",
    "| **§三：唯一 J4-only 真实网是 B07A-1 J4.11 = RESET_N（单成员）** | ❌ **不认可**（见 §三） | 该脚**物理连通分量 = 11 脚**（第三轮修正证据） |",
)

# 2) 4.2 不认可表
s = s.replace(
    "| 1 | `AUDIT_REVIEW_ROUND2.txt` §三 | 「B07A-1 J4.11 是唯一 J4-only 真实网，疑似死端」 | ❌ **不成立**。该网在联合模型里 127 个成员；分板单成员是导出隔离的必然结果 |",
    "| 1 | `AUDIT_REVIEW_ROUND2.txt` §三 | 「B07A-1 J4.11 是唯一 J4-only 真实网，疑似死端」 | ❌ **不成立**。该脚物理连通分量 = 11 脚；分板单成员是导出隔离的必然结果 |",
)

# 3) 第五节「跨板网络判定铁律」
old_rule = (
    "> **跨板网络判定铁律**：\n"
    "> 任何「孤立脚 / 悬空 / 断线」的判定，必须查 `merged_joint_73.json`（或等价联合模型），\n"
    "> **不得以单板 `.net` 的成员数为依据**——分板导出会把跨板网截断，产生伪孤立。\n"
    "> 同理，「信号数统计」也必须明确口径：分板信号数 ≠ 跨板有效信号数。"
)
new_rule = (
    "> **跨板网络判定铁律**：\n"
    "> 任何「孤立脚 / 悬空 / 断线」的判定，必须构建「板内网 + 接缝逐脚边」的\n"
    "> **物理连通图**（union-find），**不得**使用以下两种做法：\n"
    "> - ❌ 看单板 `.net` 的成员数——分板导出会把跨板网截断，产生伪孤立；\n"
    "> - ❌ 看 `merged_joint_73.json` 的成员数——它按**网名全局合并**（`merge_joint_73.py:53`），\n"
    ">   任何同名脚都会被并在一起，会掩盖真正的开路。\n"
    "> 联合模型只用于**逻辑仿真**，不能用于物理连通判定。\n"
    "> 同理，「信号数统计」也必须明确口径：分板信号数 ≠ 跨板有效信号数。"
)
s = s.replace(old_rule, new_rule)

# 4) 附录命令块
old_cmd = (
    "# 2) 核实 84 个分板单成员脚在联合模型里的连通性\n"
    "python - <<'PY'\n"
    "import json\n"
    "d = json.load(open('Simulation3/merged_joint_73.json'))\n"
    "for q in ('B07A-1_POOL2|J4.11','B10A-1_ARGMAX|J3.44','B08A-12_FC1|J1.37'):\n"
    "    k = d['pins'][q]\n"
    "    print(q, '->', k, 'members =', len(d['nets'][k]))\n"
    "PY\n"
    "```"
)
new_cmd = (
    "# 2) 核实 84 个分板单成员脚在物理连通图中的分量\n"
    "python Simulation3/.audit_probe/physical_conn.py\n"
    "```"
)
s = s.replace(old_cmd, new_cmd)

# 5) 附录实测输出
old_out = (
    "B07A-1_POOL2|J4.11 -> G::RESET_N members = 127\n"
    "B10A-1_ARGMAX|J3.44 -> G::RESET_N members = 127\n"
    "B08A-12_FC1|J1.37 -> G::RESET_N members = 127\n"
    "```"
)
new_out = (
    "=== 物理连通图验证 ===\n"
    "接缝边数: 4800 （应为 40 道 x 2 通道 x 60 脚 = 4800）\n"
    "分板单成员真实信号脚: 84\n"
    "其物理分量大小: min=3 max=23\n"
    "分量为1（真孤立）: 0\n"
    "\n"
    "  B07A-1_POOL2|J4.11 物理分量 = 11 脚\n"
    "  B10A-1_ARGMAX|J3.44 物理分量 = 8 脚\n"
    "  B08A-12_FC1|J1.37 物理分量 = 19 脚\n"
    "```\n"
    "\n"
    "> **注**：第三轮复核指出 `merged_joint_73.json` 的 127 成员是「全局同名网合并」的产物，\n"
    "> 不能作为物理连通判据。本节已据此改用物理连通图（`physical_conn.py`）。"
)
s = s.replace(old_out, new_out)

io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("patched:", orig != s)
