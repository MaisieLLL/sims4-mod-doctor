# 体检报告模板

## 环境快照
- 游戏安装：`<detect_env.py 输出的 game_root>`，版本 `<game_version_txt 或 game_bin_version>`
- 用户数据：`<detect_env.py 输出的 user_dir>`
- Mods 规模：N 文件（N `.package` + N `.ts4script`）
- 开关：`modsdisabled=?`、`scriptmodsenabled=?`、`Resource.cfg` 允许 N 层
- 已装工具：`<tool_registry.py scan 输出>`

## 证据来源
| 文件 | 时间 | 类型 | 关键结论 |
|---|---|---|---|
| `BE-ExceptionReport.html` | | Full | Possible Cause / 置信度 / Reason |
| `BE-UIExceptionReport.html` | | UI | Detection Type / UI mod 数 |
| `lastException*.txt` | | XML | categoryid / desyncdata |

## 分级清单
- L0 致命：N 项（必须改）
- L1 功能受损：N 项（可协商）
- L2 容忍：N 项（只记台账）

## 授权与执行
- 授权范围：`<用户原话>`
- 执行预览：`<N 个文件 / 操作类型 / 释放空间 / 撤回方式>`
- 执行结果：`<成功 N / 跳过 N / 原因>`
- 撤回方式：Sieve `undo` 或桌面版「设置 → 删除与忽略」

## 遗留与下一步
- 未解决：……
- 建议：……
