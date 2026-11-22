# B01_SUPERVISOR 修复与清线基线报告

- 工程：`74CNN-BRD`；文档：B01 PCB，`uuid=564310954c577de3`
- 工具：easyeda CLI v1.19.0 / daemon v1.19.0 / 连接器 1.19.0 / EasyEDA Pro 4.1.105
- 所有写操作均带 `--project 74CNN-BRD --doc 564310954c577de3` 固定 B01；操作串行执行，间隔 2–3 秒
- 写前基线：`tools/route_b01/B01_live_current.json`，`semanticSha256=93f533e794d4c6d926c21204fb4cb3a72312dfaabd20ec2fb28ba2a8c7923bde`（125 元件 / 540 走线 / 17 过孔 / 4 铜层）

## 0. 现场确认（health）

`easyeda health`：status=found，daemon v1.19.0 端口 60832，窗口 context 的 documentUuid 正确为 `564310954c577de3`，versionGate ok，hostCompatibility ok。
连接器 writeHealth 存在已知 degraded（`project.current` 假失败史），本次所有写操作均返回明确成功并用轻读复核，未出现假失败。

## 1. 修复 y 轴重叠（2 片芯片各下移 2.5mil）

| 位号 | primitiveId | 修复前 (x, y) | 修复后 (x, y) | Δy |
|---|---|---|---|---|
| U1006 | `8487280fa1b334ba` | (2304.6, -2717.19) | (2304.6, -2719.69) | -2.5 mil |
| U1020 | `12032a0eabca717c` | (2711.2, -2659.28) | (2711.2, -2661.78) | -2.5 mil |

命令与结果：

1. `easyeda pcb modify --id 8487280fa1b334ba --patch '{"x":2304.6,"y":-2719.69}' --project 74CNN-BRD --doc 564310954c577de3`
   → `ok:true`，`applied:[x,y]`，`verified:true`，回传 x=2304.6, y=-2719.69。
2. `easyeda pcb modify --id 12032a0eabca717c --patch '{"x":2711.2,"y":-2661.78}' --project 74CNN-BRD --doc 564310954c577de3`
   → `ok:true`，`applied:[x,y]`，`verified:true`，回传 x=2711.2, y=-2661.78。

轻读复核：`easyeda pcb list --project 74CNN-BRD --doc 564310954c577de3` → 125 元件；U1006 y=-2719.69、U1020 y=-2661.78，坐标落地确认。

## 2. 保存并重载

`easyeda doc reload 564310954c577de3 --project 74CNN-BRD --json`

- `status:passed`，`saved:true`，`closed:true`，`reloaded:564310954c577de3`，`activeRestored:564310954c577de3`
- `readiness.ready:true`，`componentCount:125`，`stableSamples:2`
- steps：inspect(ok) → pcb.save(ok) → document.close(ok) → close-settle("No active document"，关闭瞬间的正常中间态) → reopen(ok) → ready(ok)

`easyeda doc ready 564310954c577de3 --project 74CNN-BRD --json` → `ready:true`，`componentCount:125`，sha256 `279231752e...a356f`。

## 3. 清除半成品走线

参数确认：`easyeda pcb clear --help` → `--only` 取值为 `components,routing,copper,regions,silk`；默认保留板框（除非 `--no-preserve-outline`）与锁定对象（除非 `--include-locked`）。

Dry-run：
`easyeda pcb clear --only routing,copper --dry-run --project 74CNN-BRD --doc 564310954c577de3`
→ `deleted: {tracks:540, vias:17}`，`total:557`，`scopes:[routing,copper]`，`preserveOutline:true`，`includeLocked:false`，仅删走线与过孔。

实际清除：
`easyeda pcb clear --only routing,copper --project 74CNN-BRD --doc 564310954c577de3`

- `ok:true`，`verified:true`
- `pass1.deleted: {tracks:540, vias:17}`（与基线完全一致）
- `pass2.deleted: {}`（reload 后无引擎物化残留）
- `remainingAfterVerify.deleted: {}`（verify 后 dry-run 计数 0）

**重要插曲**：清线后第一次 `pcb track-list` 报 `staleRisk`——clear 的 verify pass 在 reload 之后又调用了一次 `pcb.page.clear`，引擎状态被标记为"自上次 reload 后被修改"。按权威流程追加一次 save+reload：

`easyeda doc reload 564310954c577de3 --project 74CNN-BRD --json` → `status:passed`，`saved:true`，`readiness.ready:true`，`componentCount:125`。

之后的权威回读 `staleRisk:false`。

## 4. 最终回读验收（权威态）

### 4.1 干净基线快照
`easyeda pcb dump --out tools/route_b01/B01_clean_baseline.json --project 74CNN-BRD --doc 564310954c577de3`

- `components:125`，`routedLines:0`，`copperLayers:4`
- `semanticSha256: c41e65a050445d948dc5bd821caf8ebd0df18d6c6d19d7dc13fcc43a0d291b03`
- 板框 bbox 与写前基线完全一致：`{minX:-5, minY:-3233.3465, maxX:3942.0079, maxY:5}`
- 附：`pcb dump --include-copper` 只读核查显示 `lines/arcs/vias/pours/poured/regions/fills` 全部为空数组，无残留铜对象。

### 4.2 走线 / 过孔计数
- `easyeda pcb track-list --project 74CNN-BRD --doc 564310954c577de3` → `count:0`，`arcCount:0`，`staleRisk:false`
- `easyeda pcb via-list --project 74CNN-BRD --doc 564310954c577de3` → `count:0`，`staleRisk:false`

### 4.3 层数
`easyeda pcb layers --project 74CNN-BRD --doc 564310954c577de3` → `copperLayerCount:4`；Top(id1)、Bottom(id2)、Inner1(id15)、Inner2(id16) 均 `layerStatus:1`、`type:SIGNAL`。

### 4.4 DRC
`easyeda pcb drc --json --timeout 120 --project 74CNN-BRD --doc 564310954c577de3`（native verdict=false，命令退出码 1 属预期）

- `total:760`，`counts: {"Connection Error": 760}`
- **Clearance Error = 0**（规则统计中不存在任何 Clearance 类违规）
- 违规对象类型：SMD Pad 155 / Teardrop 179 / TH Pad 426，均为"同网络未连接"，符合未布线板的正常表现。

### 4.5 元件与固定对象逐项对账（写前基线 vs 干净基线）

- 元件数 125 → 125，集合完全相同。
- 全量字段（primitiveId/x/y/rotation/layer）逐项比对只有 **2 处差异**：U1006.y `-2717.19→-2719.69`、U1020.y `-2659.28→-2661.78`，Δy 各 -2.5mil。
- 固定对象（LED*/Q*/R*/RP*/J* 前缀，共 99 个）：**0 处变化**。
- 板框 bbox 与 `outline` 字段完全一致；铜层数 4 → 4。

### 4.6 残留观察（未处置，供主控决策）
DRC 报出的 179 个 `Teardrop` 对象未被 `pcb clear --only routing,copper` 枚举或删除（dry-run 的 deleted 仅 tracks/vias；`dump --include-copper` 也不列出泪滴类别）。CLI 中只有离线规划命令 `pcb teardrop-delete-plan`（输出 apply 剧本），没有直接的泪滴删除动作。为遵守"不删元件/不改板框/不动 LED/Q/R/RP、不强行动作"的边界，本次**未对泪滴做任何额外写操作**。若主控认为需要，应在后续步骤单独评估。

## 5. 结论

- y 轴重叠修复：**已落地**（U1006/U1020 各下移 2.5mil，回读 verified）。
- 半成品走线：**已清 0**（540 走线 + 17 过孔，track/via list 均 0，无 staleRisk）。
- 层数：**保持 4 层**（1/2/15/16 全 layerStatus=1）。
- DRC：**Clearance Error = 0**；仅 760 条 Connection Error（未布线正常）。
- 固定对象：**零变化**；板框未变；元件 125。
- 是否干净可布线：**是**，可进入整板布线前的准备态。按主控指令，本次**未执行整板布线**，需用户确认后再做。
- 唯一待主控判断项：DRC 中 179 个 Teardrop 残留对象（见 4.6）；不影响走线/过孔=0 与 Clearance=0 的验收口径。
