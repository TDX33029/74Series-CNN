# EDA 启动即崩溃的根因与修复（2026-11-28）

## 症状

嘉立创EDA V4.1.105 启动后瞬间退出，退出码 `0x80000003`（STATUS_BREAKPOINT）。
手动双击图标也一样。多次重启无效。

## 根因

`C:\Users\Lenovo\AppData\Local\LCEDA-Pro\window-state.json` 被写坏：

```json
{
    "bounds": {
        "x": 1279, "y": 53,
        "width": 42214,      <-- 正常应为 ~1600
        "height": 20308      <-- 正常应为 ~950
    },
    "maximized": false,
    "fullscreen": false
}
```

窗口尺寸 42214 × 20308 远超屏幕，Electron 无法在该尺寸下创建窗口 → 启动即崩溃。

推测原因：渲染进程在内存高压下（4.4 GB）异常退出时，把错误的窗口尺寸写进了配置文件。

## 修复

把 `window-state.json` 改正为正常尺寸（原文件已备份为 `window-state.json.bad`）：

```json
{
    "bounds": { "x": 100, "y": 60, "width": 1600, "height": 950 },
    "maximized": false,
    "fullscreen": false
}
```

修复后 EDA 正常启动（6 个进程，主进程 574 MB）。

## 预防

**每次重启 EDA 前检查这个文件**：

```powershell
Get-Content 'C:\Users\Lenovo\AppData\Local\LCEDA-Pro\window-state.json'
```

若 width > 3000 或 height > 2000，改正后再启动。

## 相关观察

- 审计日志 `~/.easyeda-agent/audit/*.jsonl` 也会膨胀（曾达 4.4 GB），需定期归档
- daemon 日志 `~/.easyeda-agent/daemon.log` 曾达 14.6 MB，可归档
- `autoconnect` 每次会回传整页几何两次（每次 ~163 KB），大页面累积很快
- 请求超时会在 daemon 侧堆积成 FIFO 阻塞（报 `seqAbandoned`），此时需重启 EDA 清空
