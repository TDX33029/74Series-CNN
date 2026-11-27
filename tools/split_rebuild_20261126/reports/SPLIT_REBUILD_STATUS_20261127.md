# 拆分重组状态（2026-11-27 最终）

## 总体

- 48 分区 / 48 网表 / 49 composition。
- `sch_build_result.json`：**48/48 全部完成**。
- 排针审计：49/49 恰好 1 个符合规格的 64 针排针。
- LED 跟随数据线审计：0 违规。

## B04-2A / B04-2B 的恢复与重建

此前后缀失败的根因：备份中的 `B04-2_CONV1` 工程文档（BOARD/SCH）只剩元数据，但原理图页（SCH_PAGE）实际完整保存在 `第二次仿真通过-261114-1511.epro2` 内。做法：

1. 从 57 MB 备份中按文档 UUID 抽取 B04-2 相关的 6 个文档 + 26 个依赖 DEVICE/SYMBOL，构建 465 KB 精简工程 `backup_restore/B04-2_min.epro2`。
2. `project import` 导入该精简包，得到完整 B04-2 原理图（主页 105 器件，conn 页含 LEDP1/RP1/J20302）。
3. 分别导入两份，按 composition 删除对方专属器件：
   - B04-2A：删 63 个 B 专属器件，J20302 → 规格 64 针 J1，主页 43 + conn 页 2 = 45 器件。
   - B04-2B：删 42 个 A 专属器件，J20302 → 规格 64 针 J_B042B，64 器件。
4. 各自 `sch save` 后写 `sch_build_result.json`，网络名全部来自原始原理图，无需手工重连。

## 交付工程

| 板 | 工程名 | UUID |
|---|---|---|
| B04-2A | B04-2A_FINAL | 64157e5a76db43faaa5a553230a2d8b1 |
| B04-2B | B04-2B_FINAL | 971a3be652d14e099facbd8ad9055263 |

## 注意事项

- `--project` 路由在多个工程间切换时不可靠；每次操作前必须重启 EDA 并在 health 中确认上下文工程名，或显式打开目标文档后读回确认。
- 未修改 `config.inf`；未运行自动布线；未派发子代理。
- 之前 attempts 的临时工程 `B04-2_RESTORE_TEST`、旧 A 导入等可按需清理。

## 合并回主工程（2026-11-27 续）

- 方法：从修好工程的归档中离线提取原理图页源码，通过本地 HTTP + `eda.sys_FileManager.setDocumentSource()` 注入主工程目标页（命令行长度限制无法直接传 1.4MB 源码）。
- B04-2A：注入主工程旧页 `e4620f23d743e5a7`，读回 43 器件（+ conn 页 2 = 45），目标网络标签（`$2N2665`、`C1_A0_0`、`GND` 等）均在源码中。
- B04-2B：`easyeda board new --project 86c1d8c5... --name B04-2B_CONV1` 新建板（页 `93c1b4e31a06e87e`，PCB `PCB96_1`），注入源码后读回 64 器件、64 针 `J_B042B`。
- 主工程板数：90 → 91，B04-2A/B 均已就位。
- 注意：`--include-pins` 显示的 `$1Nxx` 是 wire-geometry 推断网名，源码中真实 net label 名称完整；不要据此误判。
