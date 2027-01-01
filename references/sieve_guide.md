# Sims 4 Mod Sieve CLI 使用规范

完整权威说明以 `Sims4ModSieve.Cli.exe guide` 与官方仓库 `AI-GUIDE.md` 为准；本文件只记本 skill 的调度约定。

CLI 路径由 `scripts/sieve_adapter.py` 自动探测，也可用 `--cli <路径>` 或环境变量 `SIMS4_SIEVE_CLI` 指定。

## 只读扫描（闸门 0 通过后可跑）

```powershell
Sims4ModSieve.Cli.exe config show
Sims4ModSieve.Cli.exe check-health --mods-root "<Mods>" --json "<报告路径>"
Sims4ModSieve.Cli.exe check-health --mods-root "<Mods>" --tray --tray-root "<Tray>" --json "<报告路径>"
Sims4ModSieve.Cli.exe scan-duplicates --json "<报告路径>"
Sims4ModSieve.Cli.exe scan-conflicts --json "<报告路径>"
Sims4ModSieve.Cli.exe analyze-logs --logs-root "<用户数据目录>" --json -
Sims4ModSieve.Cli.exe game-index build --game-root "<游戏根目录>"
```

- 报告路径必须在 Mods 目录外，例如 `<用户数据>\_repair_master\reports\`。
- 退出码 `0` 完成无发现，`1` 有发现（正常，读报告），`2` 参数错，`4` 执行失败。
- `scan-conflicts` 已包含重复组与脚本组；先清重复再查冲突更清晰。
- 大量重复先找目录级规律（整个备份目录被塞进 Mods），按目录整体挪出，不逐文件点。

## 严重度到本 skill 分级的映射（只是初筛，不是结论）

| Sieve 字段 | 本 skill 等级 | 说明 |
|---|---|---|
| `abnormal` + 报错日志点名 / `damaged_file` / `script_collision` / `script_not_loadable` | L0 候选 | 需结合症状确认 |
| `risk` / `incomplete` / `suspected_same_mod` / `resource_conflict` / `bundle_containment` | L1 候选 | 看资源类型：Tuning / SimData / CASPart / SimHotspotControl 影响行为；贴图、缩略图、STBL 汉化多半只影响显示 |
| `duplicate` / 汉化覆盖 / 默认替换 / 装扮重叠 | L2 | 默认只记台账 |

`certainty=possible` 时不得下断言；`resourceTypes` 用来判断覆盖性质。

## 文件操作（必须经过闸门 1）

所有操作先不加 `--apply` 预览，用户确认后再用同一批路径加 `--apply`。**本 skill 通过 `sieve_adapter.py action` 封装，未传 `--confirmed-by-user` 时拒绝 `--apply`。**

```powershell
Sims4ModSieve.Cli.exe disable --path "<文件>" --json -
Sims4ModSieve.Cli.exe disable --path "<文件>" --apply --json -
Sims4ModSieve.Cli.exe restore --path "<原路径或 .off 路径>" --json -
Sims4ModSieve.Cli.exe recycle --path "<文件>" --expect-sha256 "<最近报告里的 sha256>" --apply --json -
Sims4ModSieve.Cli.exe undo --json -
```

- 默认 `.off` 原地禁用（可随时恢复），完全相同的重复副本才建议回收站。
- `recycle` 的 `--path` 与 `--expect-sha256` 按出现顺序一一配对；哈希不符会跳过，执行后必须核对 `files[].status`。
- 只允许操作已保存的 Mods 目录、`--source` 或 `--mods-root` 内的文件；目录外会被 Sieve 拒绝。
- 每次 `--apply` 自动追加到 `%LOCALAPPDATA%\Sims4ModSieve\cli-file-operations.jsonl`；本 skill 另写 `ledger.jsonl`。
