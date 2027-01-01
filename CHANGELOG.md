# Changelog

## 1.1.0

- 新增「找 mod 与装前预检」闭环：`references/find_and_preflight.md`
- 新增只读预检脚本 `scripts/preflight.py`：DBPF 头部 / 0 字节 / 截断检查、`.ts4script` zip 容器与代码检查、未解压压缩包与嵌套压缩包识别、与现有 Mods 同名 / 同 stem / 相似名碰撞、Mods 内层级越界（`.ts4script` > 1 层、`.package` 超 `Resource.cfg` 层数）
- 合规边界细化：用户点名或提需求时可按需联网检索并告知该 mod 的官方发布页，仍不输出站点清单、不代下、不代打开
- SKILL.md 增加「找 mod 与装前预检闭环」章节与相关触发词

## 1.0.0

- 首发公开发布版：《模拟人生4·崩溃·冲突·万物归位·超级无敌修理大师》
- 七步维修闭环：环境探测 → 证据采集 → 静态体检 → 分级 → 授权 → 预览/处置 → 验证与台账
- 两级授权闸门；`sieve_adapter.py action` 未带 `--confirmed-by-user` 时拒绝 `--apply`
- L0 / L1 / L2 分级与自动清单生成（`grade_report.py`）
- BE HTML 与 `lastException` XML 解析，Sieve CLI 编排与工具注册
- 通用环境发现（`common.py`）：移除全部个人路径、用户名与本机实测数据
- 内容中立与合规边界：不主动输出第三方下载站点，用户自带内容一律受理
- 中英双语 README、MIT License
