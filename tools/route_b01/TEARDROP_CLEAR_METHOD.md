# 泪滴（Teardrop）完全清除方法（2026-11-22 实战验证）

## 问题背景
B01 走线时，旧走线清除后残留 **179 个孤立泪滴**（原生 TEARDROP 对象），
被路由器视为不可见障碍，新走线压上去后触发 23 条 Clearance Error（TearDrop-Track / TearDrop-Via / Hole-TearDrop）。

## CLI 无法删除原生泪滴（已穷尽验证）
- `easyeda api search teardrop`：742 个 eda.* 方法零匹配，无 Teardrop 类。
- `easyeda debug exec` 枚举 117 个键，无 teardrop 命名空间。
- `eda.pcb_Primitive.getPrimitiveByPrimitiveId` 对合法元件 ID 也返回 undefined。
- `pcb clear --only routing,copper` / `pcb rip-up`：删线删孔，但**删不掉原生泪滴**。
- `pcb teardrop-delete-plan` 明确声明"原生 TEARDROP 对象不在本命令范围"。
- `pcb dump --include-copper` 各铜类目全空、语义 dump 里 teardrop 提及 0 次——泪滴不在可读几何数据里，是 DRC 引擎内部对象。

## ✅ 可行方法：EDA 界面手动清除（用户 2026-11-22 实操成功）
在嘉立创 EDA Pro 界面依次点击：

**工具 → 泪滴 → 移除并应用**

这一步可**完全清除所有泪滴**（含孤立残留）。用户实操验证有效，全部清除完成。

## 后续遇到泪滴残留时的标准处理
1. 若 DRC 报 TearDrop 相关 Clearance / 大量 `objType: "Teardrop"` 的 Connection Error，
   且 CLI 无法删除 → 直接在 EDA 界面执行「工具/泪滴/移除并应用」。
2. 清除后回读 DRC 确认 Teardrop 对象归零，再继续布线。
3. 不要用 debug.exec_js 绕过（SKILL 规范禁止），也不要盲目 rip-up（删不掉泪滴）。

## 关联文件
- `B01_ROUTE_ATTACK_REPORT.md`：泪滴阻塞的三方向攻坚分析。
- `B01_ROUTE_FINAL_REPORT.md`：泪滴导致 23 Clearance 失败并回滚的记录。
