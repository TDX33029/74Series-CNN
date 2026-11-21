# 执行/应用子代理提示词（已归并，请读主控文件）

> **本文件已归并到主控文件 `PCB_BATCH_PROCESS.md`。旧的 plan.json 执行模板已作废。**
>
> 新对话用法：引用 `@PCB_BATCH_PROCESS.md`（及 `@LAYOUT_LESSONS_20261121.md`）后下发
> **"处理 <组名> 组所有 PCB 布局"**。应用代理对应主控文件的
> **阶段 3**：1 个代理独占 EDA、串行，用 `tools/layout_tools/apply_xy.py` 同时设 X+Y
> （回读一致性硬校验内置），逐板重导出 `_after.json` → check_all_overlap → simulate → eda_drc。
>
> 具体派发提示词、可执行验证命令、回滚与验收规则全部见主控文件第 6 节。
> 板清单与 uuid 从 `BOARD_PROCESS_ORDER.json` 按组名动态解析。
>
> **重要**：历史文件（旧数据包/旧布局/旧备份/旧规范中的异常结论）一律不参考。
> 用户已修好全部板框与排针，当前 EDA 中它们正常，一切以重新导出的数据为准。
