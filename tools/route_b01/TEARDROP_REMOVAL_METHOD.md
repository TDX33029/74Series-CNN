# 泪滴（Teardrop）清除方法 —— EDA 界面手动操作（2026-11-22）

## 背景 / 何时用

74Series-CNN 板的走线流程中，旧走线被 `pcb clear --only routing,copper` 或 `pcb rip-up` 清除后，
会残留**原生 TEARDROP（泪滴）对象**（B01 曾残留 179 个）。这些孤立泪滴：
- 不被 `clear --only routing,copper` / `rip-up` 枚举删除；
- 不在 `pcb dump --include-copper` 的铜类目里出现（几何数据里 teardrop 提及 0 次），是 DRC 引擎内部对象；
- `teardrop-delete-plan` 明确"原生 TEARDROP 不在本命令范围"；
- `eda.*` API 无 Teardrop 类（16 个 Primitive 命名空间均无），`api search teardrop`（742 方法）零匹配；
- 会与新走线冲突产生 Clearance Error（B01 曾因此 23 条违例），或表现为大量 Teardrop 类 Connection Error。

## ✅ 有效方法（用户实操验证）

**在嘉立创 EDA Pro 界面手动操作：**

> **工具（Tools）→ 泪滴（Teardrop）→ 移除并应用（Remove and Apply）**

用户于 2026-11-22 用此方法一次性清除了 B01 全部残留泪滴，确认有效。

## 后续遇到泪滴残留时的标准处置

1. 先尝试 typed CLI：`pcb clear --only routing,copper`（带 verify pass：clear→save→reload→再清）。
2. 若 DRC 仍报 Teardrop 类违例 / 大量 Teardrop Connection Error → **不要浪费时间找 CLI 路径**，直接请用户在 EDA 界面执行「工具 → 泪滴 → 移除并应用」。
3. 清除后 save + doc reload + 回读 DRC 确认 Teardrop 归零，再继续布线。

## 关联经验

- 4 层分批布线曾因孤立泪滴触发 23 Clearance（17 TearDrop-Track + 3 TearDrop-Via + 3 Hole-TearDrop）。
- 外科修复法（typed `pcb track-delete`/`via-delete` 删除与泪滴冲突的新铜）可行但不是根治；根治是上面的界面移除泪滴。
- 详见 `B01_ROUTE_ATTACK_REPORT.md`、`B01_ROUTE_FINAL_REPORT.md`。
