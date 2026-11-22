# easyeda-agent skill 布线能力研究报告（B01 试点前置研究）

- 研究日期：2026-11-22
- 研究性质：**只读研究**。未执行任何清线、改层、布线、保存或其他写入操作；未执行/修改 `tools/route_b01/` 下任何脚本。
- 工具版本：easyeda CLI / daemon 均为 **v1.19.0**，skill `1.19.0`
- 证据来源：`easyeda --help` / `<子命令> --help` / `easyeda actions` / `easyeda api` / `easyeda health` / `easyeda skill read --stage ...` 实测输出，以及 skill 离线文档正文；B01 状态来自既有历史产物只读解析（明确标注，非现场回读）。

---

## 1. CLI 可用性

### 1.1 位置与调用

| 项 | 证据 |
|---|---|
| CLI 可执行文件 | `which easyeda` → `/c/Users/Lenovo/.local/bin/easyeda`；Windows 路径 `C:\Users\Lenovo\.local\bin\easyeda.exe` |
| 版本 | `easyeda --version` / `easyeda version` → `easyeda-agent v1.19.0`；skill `.version` = `1.19.0` |
| 顶层命令 | `easyeda --help` 列出：actions, api, apply, audit, blocks, board, bom, call, completion, daemon, debug, doc, editor, health, help, lib, notify, pcb, project, sch, skill, spec, update, version, view, web, workflow |
| 全局路由参数 | `--project <名称/uuid>`（按工程路由，避免 windowId churn）、`--doc <PCB uuid/名>`（把写操作 pin 到指定 PCB，CLI 在派发前实时确认，消除文档切换竞态）、`--host 127.0.0.1`、`--ports 60832-60841` |

### 1.2 health 检查结果（关键阻塞）

`easyeda health`（= `daemon health` alias）实测输出要点：

```json
{
  "status": "found",
  "host": "127.0.0.1",
  "ports": "60832-60841",
  "found": { "port": 60832, "service": "easyeda-agent",
             "raw": { "pid": 26032, "version": "v1.19.0", "status": "ok", "windows": [] } },
  "versionGate": { "cli": "v1.19.0", "daemon": "v1.19.0", "verdict": "ok" },
  "hostCompatibility": { "baseline": "4.0.0", "recommended": "4.1.60", "verdict": "skipped" },
  "checks": [
    { "name": "daemon", "status": "ok", "detail": "v1.19.0 运行在端口 60832" },
    { "name": "connector", "status": "fail",
      "detail": "没有 EasyEDA 窗口连上 daemon",
      "fix": "在 EasyEDA Pro 导入连接器 .eext（GitHub Release 或立创插件市场），打开工程，并开启「设置 → 允许外部交互」" }
  ]
}
```

结论：
- daemon **在跑**（PID 26032，端口 60832），CLI/daemon 版本一致（`versionGate.verdict=ok`）。
- **connector 未连接：`windows: []`，`connector: fail`。当前无法连接用户已打开的 Web EDA / 工程 / 文档，无法做任何现场读写或 DRC。**
- 宿主版本无法验证：`hostCompatibility.verdict=skipped`（因 connector 未连）。**V4 状态尚未确认**。
- 修复动作（需用户侧）：EasyEDA Pro 导入连接器 `.eext`、打开工程、高级 → 扩展管理器 → 已安装 → 选中连接器 → Enabled + 开启「允许外部交互」；之后重跑 `easyeda health --project <工程名>`、`easyeda doc ls --project <工程名>`。`environment-setup.md` 明确：未开外部交互时 `sys_WebSocket.register()` 直接抛错，daemon 侧只表现为 "Daemon not found"，**不要重启 daemon**。

### 1.3 与旧 49620 网桥的关系

- 新工具是**独立连接器体系**：本地 daemon（固定监听 **60832**，范围 60832-60841）+ EasyEDA 侧 `.eext` 连接器，通过 `eda.*` 官方接口工作。`environment-setup.md` 明确「当前默认固定监听 60832，连接器重试该端口」。
- 旧 49620 是官方 easyeda-api 网桥（localhost:49620 的 autoRouting beta API）端口。**新 CLI 不复用 49620**，二者是不同进程/不同链路。
- 但**底层自动布线引擎是同一个官方 API**：`easyeda api search autoRouting` → `eda.pcb_Document.autoRouting @alpha ... autoRouting(props?: IPCB_AutoRoutingProps): Promise<IPCB_AutoRoutingResult>`；CLI help 标为 `@beta`（since pro-api-types 0.4.25，Web 4.1.78 实测可用），索引与文档标注不一致，如实记录。

---

## 2. 布线能力

### 2.1 命令全集（`easyeda pcb --help` 实测）

布线/铜相关子命令（非穷举，按职责分组）：

- **自动/启发式布线**：`autoroute`、`route`（`solve`/`check`）、`route-short`、`route-critical`、`plan-apply`、`import-autoroute`、`export-dsn`
- **手工铜**：`track`、`track-list`、`track-delete`、`track-lock`、`via`、`via-list`、`via-delete`、`via-stitch`、`via-fence`、`via-hop`、`via-bond`、`beautify`、`teardrop-*`
- **拆线/清板**：`rip-up`、`clear-routing`、`clear`
- **铺铜/内电层/禁布**：`pour`、`pour-list`、`pour-rebuild`、`pour-fit`、`pour-clean`、`pour-delete`、`poured-list`、`power-planes`、`power-pour`、`region`、`fill`
- **层叠/层**：`layers`、`layer-set`、`layer-visibility`、`stackup`（`show`/`set`）
- **网络/规则**：`nets`、`net-class`、`net-classes`、`diff-pair`、`eq-group`、`config`、`drc-rules`、`drc-rules-set`
- **回读/验证**：`dump`、`report`、`net-path`、`drc`、`check`、`routability`、`board-info`、`snapshot`、`save`

### 2.2 action 目录（`easyeda actions` 实测）

共 **199** 项 action；按 `name`/`description` 过滤 routing|track|via|copper|pour|fill|plane|rip-up|layer|net|drc|stackup|teardrop|region|clear 命中 **98** 项。布线核心：

| action | 域 | 阶段 | mutates | confirmation | 说明 |
|---|---|---|---|---|---|
| `pcb.route.auto` | pcb | 2 | T | layout | 官方 autoRouting (@beta) |
| `pcb.route.rip_up` | pcb | 2 | T | layout | 可靠拆线（tracks+arcs+vias） |
| `pcb.route.delete` / `pcb.route.via_hop` | pcb | 2 | T | layout | 按 id 外科删除 / 组合换层跳线 |
| `pcb.line.create` / `pcb.line.list` | pcb | 2 | T/F | layout / none | 导线创建与回读 |
| `pcb.via.create` / `pcb.via.list` | pcb | 2 | T/F | layout / none | 过孔创建与回读 |
| `pcb.track.lock` | pcb | 2 | T | design | 锁定铜（自动布线保留） |
| `pcb.clear_routing` | pcb | 2 | T | layout | 原生 clearRouting（@alpha，优先 rip-up） |
| `pcb.pour.*` / `pcb.fill.*` / `pcb.region.*` | pcb | 2 | 混合 | layout / none | 铺铜/填充/禁布区 |
| `pcb.stackup.set` | pcb | 2 | T | layout | 铜层数 2\|4\|6\|…\|32 + 内层类型 |
| `pcb.import_autoroute` / `pcb.export.dsn` | pcb | 2 | T / F | layout / dedicated | 外部路由器结果导入/导出 |
| `pcb.drc.check` / `pcb.config.get/set` / `pcb.net_class.*` | pcb | 2 | 混合 | none / layout | DRC 与规则 |

注意：action 的 `access.confirmation` / `effect` 只是能力元数据，`easyeda actions --help` 与 SKILL.md 均明确「元数据不授予用户批准，也不证明 live daemon/connector 支持」。

### 2.3 自动布线触发与参数（`easyeda pcb autoroute --help` 实测）

默认引擎：官方 `eda.pcb_Document.autoRouting`，与原生「布线 → 自动布线」同一引擎、**无弹窗**。

```bash
easyeda pcb autoroute --layers 1,2 --ignore-net GND --ignore-net XTAL_P
```

| 参数 | 含义（help 原文要点） |
|---|---|
| `--layers ints` | 官方路由器允许使用的铜层 id，例 `1,2`；**省略 = 所有信号层**。内层 id 从 `pcb layers` 读（B01 历史产物：Inner1=15, Inner2=16） |
| `--net strings` | 只布这些网（可重复/逗号分隔；省略 = 所有未布网） |
| `--ignore-net strings` | 排除的网（典型：待铺铜 GND、已手布并锁定的关键网） |
| `--optimize string` | `completion`（布通率，默认）\| `faster`（速度） |
| `--corner string` | `45`（默认）\| `90` |
| `--timeout duration` | 官方路由器请求预算，**默认 10m0s** |
| `--router string` / `FREEROUTING_CMD` | 外部引擎兜底（DSN→SES）；`--keep` 保留中间 SES |
| `--force` / `--force-unsafe` | deprecated：workflow stage 已不再 gate routing |

行为与现场要点（`pcb-routing.md` 第 129–140 行 + help）：
- **现有 tracks/vias 一律保留**；`pcb track-lock` 锁定的手工关键网不会被破坏；若有锁定原语消失则命令失败。
- `success:true` **只表示路由器已启动**；必须以 `successNetsCount` / `failedNets` 和新建铜计数为准。
- 失败网处理顺序：rip-up 挡路同类网（save→reload 证实 0 轨）→ 先布失败网 → 再布其余；仍不通再手布换层绕行。
- 路由器可能把过孔贴近已锁定的宽线（实测 2.8 mil），每轮跑 `pcb check` 查间距；路由器给电源网用的细线（实测 7.06 mil）会触发 `width-under-spec`。
- 外部引擎路径：`getDsnFile` 会丢 keep-out 区域（`pcb export-dsn` 默认会重新注入禁布区），需核对 DSN 再信任。

**超时/异步机制对比（重点）**：
- 旧网桥：`full_autoroute_result.json` 实测 `wallSec 180.3` → `timed out after 180000ms`（client 端 180s 硬超时）。
- 新 CLI：默认 `--timeout 10m0s`（600s），可 `--timeout 15m` 进一步放宽；同一窗口的调用由 daemon **串行执行**（SKILL.md 工作循环第 5 步）；autoroute 是带请求预算的**同步等待**（有 timeout 预算，不是 fire-and-forget）。分批能力由 `--net` / `--ignore-net` 精确提供，回读以实际铜为准，不只看 `success`。
- 注意：底层仍是同一个官方 autoRouting API，服务端行为可能相同；改进在于 client 等待窗口、分批参数与铜回读验收，而非换发动机。

### 2.4 其他布线引擎

- **`pcb route-short`**（启发式短线，daemon 内运行，非官方 autoRouting、非 Freerouting）：每网 MST，短跳（曼哈顿 ≤ `--max-len`，默认 1000 mil）用 L 形线；障碍感知选穿越最少他网铜的方向；**默认多层**（`--no-multilayer` 才禁用，超时/跨层跳用 via 绕到备用铜层）；按 net class 线宽（`--width-signal` 默认 10 mil、`--width-power` 默认 20 mil、`--width` 覆盖全部）；`--corner 90|45|round`。**不是 maze router**（无 push-shove/vias/rip-up），应在 `auto-place` 之后跑并用 DRC 验证。
- **`pcb route-critical`**（P7.0 关键网优先）：4+ 铜层 → `power-planes`；2 层 → `power-pour`；差分包识别（电路块信号映射 90Ω/120Ω + 名称扫描 X_P/X_N 等）→ 45° 布线 + 长度/skew（默认 5 mil）测量，超预算**报告**不静默接受；最后 `pcb.track.lock`。`--spec` 的 `stackup.layers` 权威，与活板不一致或缺层证据时**拒绝**；`--allow-stackup-change` 仅在用户已明确授权时允许 2→4 层。
- **`pcb power-planes`**（4 层电源分配）：要求 ≥4 层；GND 内层（默认 id 15）+ power 内层（默认 id 16），via-stitch 每个电源/地焊盘，铺铜，GND 层翻 `内电层/PLANE` 并 rebuild；`--dry-run` 做同样叠层预检并输出 current/target 层数与证据。现场验证 DRC 31→0；已知风险：Web 4.1.60 上 Inner1/Inner2 的 `PLANE` 类型**重载后回退成 SIGNAL**（`pcb-config.md` 第 84–88 行），正片铜保留，最终以 DRC 为准。
- **`pcb route solve/check` + `pcb plan-apply`**（离线寻路 + 写回对账）：纯离线读 `pcb dump --include-copper` 快照，生成 SVG 人审预览；`plan-apply --dry-run` 先看将删/增数量，写回按每网每层总线长、线宽加权线长、过孔位置集合对账，最多 `--passes` 轮；不保存、不重铺、不跑 DRC，成功后仍需 `pour-rebuild → save → doc reload → drc`。
- **底层 API 索引**：`easyeda api --help` → 93 namespaces / 742 methods（来自 @jlceda/pro-api-types），可用 `easyeda api search/show` 自发现。

### 2.5 4 层板 / 内层 / 过孔支持结论

**支持，证据充分：**
- `autoroute --layers` 可指定任意信号层 id（含内层）；`pcb.stackup.set` 支持 2|4|6|…|32 层及内层 SIGNAL/PLANE 类型。
- `power-planes` 专为 4+ 层设计，使用 Inner1(15)/Inner2(16) 做内电层并 via-stitch。
- `via` / `via-hop`（stub→via→hop-track→via→stub）/ `via-stitch` / `via-fence` / `via-bond` 覆盖过孔场景；`pcb-routing.md` 连通性真值表已订正：track↔via、via-on-track 均算连通（此前「必须 bond fill」的结论已撤回）。
- `route-short` 默认多层（过孔绕行）。
- 注意：`pcb.line.create` 的层 id 必须从 `pcb layers` 实测读取（id 3 是丝印层，不是铜）。

---

## 3. dry-run / preview 支持（逐命令实测）

| 命令 | `--dry-run` | 说明 |
|---|---|---|
| `pcb autoroute` | **无** | 整板自动布线**不能直接预览**；只能靠写前 `pcb dump --include-copper` 快照备份 + 先清干净 |
| `pcb route-short` | 有 | 打印布线计划，不画铜 |
| `pcb route-critical` | 有 | 计划 + 关键网识别，不变更 |
| `pcb power-planes` | 有 | 同叠层预检，输出 current/target 层数 |
| `pcb plan-apply` | 有 | 看将删除/新增数量，只读 |
| `pcb clear` | 有 | 报告删除计数（破坏性操作要求先 dry-run 等用户确认） |
| `pcb refine` / `pour-fit` / `via-stitch` / `via-bond` / `config` / `drc-rules-set` | 有 | 各自计划预览 |
| `pcb rip-up` / `import-autoroute` / `track-lock` / `pour-rebuild` / `stackup set` / `pcb drc` | 无 | 需注意 |

其他预览手段：
- `pcb route solve/check` 纯离线，生成 JSON + 同名 SVG（整板显示焊盘、过孔、已有走线、铺铜、禁线区、候选路径与净距光晕），是人审预览，不写编辑器。
- `pcb snapshot --fit-mode board` 出 board-fitted PNG（视觉预览，非对象级导出）。
- `pcb dump --include-copper --out f.json` 生成带 SHA256/capture 元数据的快照（`f.json` + `f.json.capture.json`），是写前/写后对账基线。

---

## 4. 数据契约与回读

### 4.1 工作循环要求（SKILL.md 第 29–30 行）

- 稳定检查点显式保存；最终完成 `save → doc reload → fresh readback/render`。
- **必须返回布尔 `saved:true`**；`saved:false`、缺失或其他类型都是失败；外层 `ok:true` 与 autosave 不替代保存证据。
- 即时读取可能带 `staleRisk`（仅用于诊断）；最终叠层/几何/规则证据在 save/reload 后重读。

### 4.2 回读命令

| 目的 | 命令 |
|---|---|
| 几何+铜全快照 | `easyeda pcb dump --include-copper --out b01.json --project <P> --doc <uuid>`（routing/vias/pours/poured/regions/fills 分类标 available/unknown，缺测不等于空） |
| 走线/过孔清单 | `pcb track-list [--net N] [--layer id]`；`pcb via-list [--net N]` |
| 板层/叠层 | `pcb layers`；`pcb stackup show` |
| 逐网长度/网络类统计 | `pcb report` |
| 有序焊盘路径举证 | `pcb net-path --from A.1 --through B.2 --to C.3 --layer 1 [--json]`（**排除铺铜与内电层**，FAIL 只表示「未被 listed routed copper 证明」，整板开路仍靠 DRC） |
| 原生 DRC | `pcb drc --json --timeout 120`（扁平违规、坐标 mil；`passed:false` 是失败；超时不要循环重试，应把窗口置前台跑一次） |
| DFM 审计 | `pcb check --json --strict`（dangling-end / acute-angle / overlapping-via / 3W 耦合 / netless-pour / via-crosses-plane / power-not-poured / width-under-spec 等） |
| 铺铜后实际铜岛 | `pcb poured-list`（区别于 `pour-list` 的可编辑边界） |
| 可布性（布局确认前必跑） | `pcb routability --board b01.json --out routability.json`（`trapped` 非空属布局 finding） |

### 4.3 标准保存-重载-回读序列

```bash
easyeda pcb save --project <P> --doc 564310954c577de3          # 必须 saved:true
easyeda doc reload 564310954c577de3 --project <P> --json       # 保存+关闭+重开（刷新每文档引擎状态）
easyeda pcb pour-rebuild --project <P> --doc 564310954c577de3  # 重载后规则/铺铜重算
easyeda pcb dump --include-copper --out b01-final.json --project <P> --doc 564310954c577de3
easyeda pcb drc --json --timeout 120 --project <P> --doc 564310954c577de3
```

陷阱：`plan-apply` 类写回后，编辑器会合并共线段落产生新 ID，因此**不能只按 ID 删线再回读**，必须靠带线宽的回读对账；外科手术式编辑后 DRC 报同网（多为 GND）Connection Error 常是铺铜连通性 stale，先 `pour-rebuild` 再判断（`pcb-routing.md` 第 232–235、278–281 行）。

---

## 5. 关键约束：整板布线前的用户确认

SKILL.md 第 46 行与 `pcb-layout.md` 第 175–204 行的硬性要求：

1. **展示最新回读版本并获用户确认后进入整板布线**；确认前仅允许规则范围内的**电源模块局部连接**（LDO/DCDC：输入电容→芯片、芯片→输出电容、局部 GND 回流、必要 EP/地过孔）。该例外**不含**跨模块电源主干、普通信号、全局铺铜或缝合孔。
2. 确认前须形成「布局复核包」：当前 board/layout 输入哈希、器件总数、全部成员 anchor/角度/层/锁定状态；第 2 轮 fresh 整板预览；固定坐标/板内/禁区/重叠/间距/关键模块关系事实；两轮 review manifest；第 2 轮 fresh dump 上的 `pcb routability` 结果（`trapped` 非空不能请求确认）；保留的出口/通道；未完成项。存在机械违规、缺测或保存重载失败时不得请求确认。
3. 用户明确回复「OK」「布局确认」「可以布线」才算确认；确认记录写明**基线哈希、时间、用户原话**。用户自行调整后，Agent 必须先重新 dump 重建基线再检查。
4. **没有用户对当前回读版本的明确确认，不开始上述例外之外的 track/via/pour 写入，也不运行会改变整板铜的自动布线命令。** 该记录是设计评审记录，不是 workflow/stage、评分、版本许可或 CLI 解锁令牌。

**对 B01 的意义（如实报告主控）**：主控转述「用户已明确授权 B01 走线」，但 skill 要求的是「对**当前回读版本的布局复核包**的确认」，与「授权走线」不是同一件事；尤其 B01 曾被中途停止且处于半成品（第 6 节），布局/铜可能已变化。按 skill 流程，正式整板 autoroute 之前应先出 fresh dump + routability + 预览，向用户展示并取得对**该版本**的确认；至少应由主控明确决定是否补这一步，并留存基线哈希与用户原话。本研究不替主控做此决定。

---

## 6. B01 当前状态（只读检查）

### 6.1 CLI 现场检查：无法执行

`easyeda health` 显示 connector fail / `windows: []`，因此**无法用新 CLI 现场只读确认** B01 当前层数、走线数、过孔数、DRC。必须在连接器恢复后按第 7.1 节现场回读。

### 6.2 旧网桥历史产物（只读解析 `tools/route_b01/`，非现场回读，可能过期）

| 文件 | 关键内容 |
|---|---|
| `B01_before_route.json` / `B01_after_4layer_check.json` | `doc.uuid = 564310954c577de3`，`nPads = 752`，`n(comps) = 125`（与任务描述一致） |
| `layers_before.json` | 改之前启用的铜层只有 **Top(1) / Bottom(2) = 2 层** |
| `set_layers_4_result.json` | `setResult=true`；Top(1)/Bottom(2)/**Inner1(15)/Inner2(16)** `layerStatus=1`，Inner3+ 关闭 → **已被改为 4 层** |
| `full_autoroute_result.json` | `wallSec=180.3`，`result=null`，`err="Request … timed out after 180000ms"` → 证实**旧网桥 180s client 超时** |
| `batch_test_result.json` | 25 网一批，100.4 s，`successNetsCount=25`，`lineCount=157`, `viaCount=4` |
| `batch_progress.jsonl` | idx0 `curl failed rc=28`（超时）；idx1 `successNetsCount=25` 但 `failedNets` 又列出 25 个网名（**语义矛盾**），`lineCount=311`, `viaCount=10`, `duration=292171ms` |
| `async_progress.jsonl` | idx0 `lineCount=150`, `viaCount=3`；idx1 `lineCount=376`, `viaCount=8`（用户所说「约 150 条线/3 过孔的一批」对应 idx0） |
| `drc_result.json`（23:10 抓取，在后续批次之前） | `Connection Error`：202 项，`count=727` → 大量未连接 |

**半成品判定**：B01 已被旧流程改成 **4 层板**，且至少有两批走线落地（约 150+376=**526 条线**、3+8=**11 个过孔**，假定全部持久化）；历史 DRC 有 202 条连接错误。之后代理被停止，当前真实持久状态未知。这些是旧网桥产物，**不能替代新 CLI 的 fresh readback**。

---

## 7. 推荐操作方案（B01 整板走线）

> 以下命令均为**建议序列，本次研究未执行任何一条**。`<P>` 为工程名（连接恢复后用 `easyeda doc ls --project <P>` / `health` 确认）；`--doc 564310954c577de3` 用于 pin 住 B01，避免文档切换竞态。内层 id：Inner1=15、Inner2=16。

### 7.0 前置阻塞（必须先做）
用户在 EasyEDA Pro 导入连接器 `.eext`、打开工程、开启「允许外部交互」，然后：
```bash
easyeda health --project <P>              # connector 必须 ok；核对 hostCompatibility 为 V4
easyeda doc ls --project <P>              # 找到 B01 PCB 文档名/uuid
```

### 7.1 现场只读基线（确认半成品真实状态）
```bash
easyeda pcb board-info --project <P> --doc 564310954c577de3
easyeda pcb layers --project <P> --doc 564310954c577de3              # 确认 4 层：1,2,15,16
easyeda pcb stackup show --project <P> --doc 564310954c577de3
easyeda pcb dump --include-copper --out b01-baseline.json --project <P> --doc 564310954c577de3
easyeda pcb track-list --project <P> --doc 564310954c577de3          # 数现有走线
easyeda pcb via-list --project <P> --doc 564310954c577de3            # 数现有过孔
easyeda pcb drc --json --timeout 120 --project <P> --doc 564310954c577de3
```
`b01-baseline.json` 即写前快照（因为 `autoroute` 无 dry-run，这是唯一的回滚依据）。

### 7.2 清干净半成品（写操作，先 dry-run）
```bash
easyeda pcb clear --only routing,copper --dry-run --project <P> --doc 564310954c577de3
easyeda pcb clear --only routing,copper --project <P> --doc 564310954c577de3
# clear 默认自带 verify：清 → save → doc reload → 二遍清 → 最终 dry-run 计数（remainingAfterVerify 必须为 0）
```
- 若只想清走线/过孔而保留铺铜与器件，用 `easyeda pcb rip-up`（无 dry-run，保留板框与锁定铜，`--net` 可限定范围）。
- 不用 `clear-routing`（@alpha，可能不可用且不保护未锁定板框）。
- `clear` 无 undo、有确认门控，**执行前必须把 dry-run 删除计数交用户确认**（skill 文档明确要求）。

### 7.3 确认 4 层（写操作，仅在 7.1 显示不是 4 层时）
```bash
easyeda pcb stackup set --layers 4 --project <P> --doc 564310954c577de3   # 改层数需用户授权
easyeda pcb layers --project <P> --doc 564310954c577de3                   # 回读确认
```
历史产物显示旧流程已设为 4 层，预期此步无需执行。

### 7.4 布局回读 + 用户确认（skill 流程要求，见第 5 节）
```bash
easyeda pcb dump --out b01-layout.json --project <P> --doc 564310954c577de3
easyeda pcb routability --board b01-layout.json --out b01-routability.json
easyeda pcb snapshot --fit-mode board --project <P> --doc 564310954c577de3
```
展示回读包并等待用户对**该版本**明确确认（记录哈希/时间/原话），再进入整板布线。

### 7.5 关键网/电源优先（P7，先 dry-run 再写）
```bash
easyeda pcb route-critical --project <P> --doc 564310954c577de3 --dry-run
easyeda pcb power-planes --project <P> --doc 564310954c577de3 --dry-run   # 4 层预检：GND=15, power=16
easyeda pcb power-planes --project <P> --doc 564310954c577de3 --gnd-layer 15 --power-layer 16
easyeda pcb drc --json --timeout 120 --project <P> --doc 564310954c577de3
```
B01 为 74HC 数字板，预计无差分对；`route-critical` 会识别并跳过。注意 Inner PLANE 类型重载可能回退，以最终 DRC + 正片铜为准。

### 7.6 整板布线（正式写入）
```bash
# 首选：官方路由器（无 dry-run；已有铜/锁定铜保留）
easyeda pcb autoroute --project <P> --doc 564310954c577de3 \
  --timeout 15m --optimize completion --ignore-net GND
# --layers 省略 = 所有信号层（含 Inner1/Inner2）；若只允许外层则 --layers 1,2
# 若官方路由器再次超时/失败：按 --net 分批重试，或先 route-short 再 autoroute 收尾
easyeda pcb route-short --project <P> --doc 564310954c577de3 --dry-run   # 启发式短线预览（支持多层+via）
easyeda pcb route-short --project <P> --doc 564310954c577de3
```
验收以 `successNetsCount` / `failedNets` + `pcb track-list` / `pcb via-list` 实际铜为准，不能只看 `success:true`。失败网按 `rip-up 挡路网 → 先布失败网 → 再布其余` 处理；每轮 `pcb check` 查间距。

备选（对账更严格、可 dry-run）：`pcb route solve/check` 离线解题 → `pcb plan-apply --dry-run` → `plan-apply --project-uuid <工程uuid>` 写回，写后按线长/线宽/过孔集合对账。

### 7.7 DRC / DFM / 报告
```bash
easyeda pcb pour-rebuild --project <P> --doc 564310954c577de3
easyeda pcb drc --json --timeout 120 --project <P> --doc 564310954c577de3   # passed 必须为 true
easyeda pcb check --json --strict --project <P> --doc 564310954c577de3      # DFM 审计
easyeda pcb report --project <P> --doc 564310954c577de3                     # 逐网长度/网络类
```
DRC 超时时把 EDA 窗口置前台跑**一次**，不要循环重试。

### 7.8 保存 → 重载 → 新回读（最终证据）
```bash
easyeda pcb save --project <P> --doc 564310954c577de3                 # 必须 saved:true
easyeda doc reload 564310954c577de3 --project <P> --json
easyeda pcb pour-rebuild --project <P> --doc 564310954c577de3
easyeda pcb dump --include-copper --out b01-final.json --project <P> --doc 564310954c577de3
easyeda pcb track-list --project <P> --doc 564310954c577de3
easyeda pcb via-list --project <P> --doc 564310954c577de3
easyeda pcb drc --json --timeout 120 --project <P> --doc 564310954c577de3
```
将 `b01-final.json` 与 `b01-baseline.json` / 目标网络表对账，作为 B01 试点验收证据；其余 46 块板再按同一 SOP 复用。

---

## 8. 结论摘要（回传主控要点）

1. **工具能用但有前置阻塞**：CLI/daemon v1.19.0 正常、版本一致，但 **connector 未连接**（无 EDA 窗口），当前无法现场读写/DRC，也无法验证 V4；需用户导入 `.eext`、开工程、开「允许外部交互」。
2. **端口独立**：新工具 daemon 固定 60832（范围 60832-60841），**不是**旧 49620；是独立连接器，但整板自动布线底层仍是同一个官方 `eda.pcb_Document.autoRouting`。
3. **布线能力强**：官方 `autoroute`（`--layers/--net/--ignore-net/--optimize/--timeout`）、启发式 `route-short`、关键网 `route-critical`、`power-planes`、`route solve/check + plan-apply`、外部 DSN/SES；**支持 4 层、内层、过孔**。
4. **超时改进**：autoroute 默认 10 分钟（可加大），并可用 `--net` 分批；但底层 API 相同，仍需以实际铜回读验收，不能只看 `success:true`。
5. **dry-run 局限**：`autoroute` **无 dry-run**；`route-short`/`route-critical`/`power-planes`/`plan-apply`/`clear` 有。写前必须 `pcb dump --include-copper` 做快照。
6. **流程约束**：skill 硬性要求「展示最新回读版本并获用户确认后进入整板布线」；授权走线 ≠ 对当前回读版本的确认，建议主控决定是否补这一步。
7. **B01 半成品**：历史产物显示已从 2 层改为 **4 层**（Top/Bottom/Inner1=15/Inner2=16），至少两批线落地（约 526 线 / 11 过孔），历史 DRC 202 条 Connection Error；当前真实状态须 connector 恢复后现场只读回读。
8. **未执行任何写入**，本报告为纯只读研究。
