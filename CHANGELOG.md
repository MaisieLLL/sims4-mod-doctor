# Changelog

## 1.0.0

- 首发公开发布版：《模拟人生4·崩溃·冲突·万物归位·超级无敌修理大师》
- 七步维修闭环：环境探测 → 证据采集 → 静态体检 → 分级 → 授权 → 预览/处置 → 验证与台账
- 两级授权闸门；`sieve_adapter.py action` 未带 `--confirmed-by-user` 时拒绝 `--apply`
- L0 / L1 / L2 分级与自动清单生成（`grade_report.py`）
- BE HTML 与 `lastException` XML 解析，Sieve CLI 编排与工具注册
- 通用环境发现（`common.py`）：移除全部个人路径、用户名与本机实测数据
- 内容中立与合规边界：不主动输出第三方下载站点，用户自带内容一律受理
- 中英双语 README、MIT License
