# Changelog

## 1.2.1

- 兼容 SkillHub 上传校验：`SKILL.md` frontmatter 补齐 `slug` / `displayName`，`description` 去掉 ASCII 冒号加空格（`stability: finding` → `stability - finding`），避免平台简易解析器读错或截断
- 新增 SkillHub 专用发布包：剔除 `.gitignore`，`LICENSE` 以 `LICENSE.md` 入包（平台白名单不接受无扩展名文件，且没有排除机制）
- 无功能改动

## 1.2.0

- 新增「补丁日一键体检」：`scripts/patch_day.py`（只读）+ `references/patch_day_playbook.md`
  - 一条命令合并三源证据：BE 报告 / `lastException`、Sieve `check-health` / `scan-conflicts` / `analyze-logs`、用户自备的兼容状态表（CSV / JSON，列名与分隔符容错）
  - 产出 `patch_day.json` + `patch_day_brief.md`：必坏清单（L0）、可能坏（L1）、仅参考（watch）、更新顺序、兼容表统计、未对应线索、授权选项
  - 必坏判定：兼容表 Broken/Obsolete、BE Broken 段、BE 高置信 ≥70%、Sieve 损坏或健康检查异常；可能坏：BE 点名、低置信可能原因、日志调用栈、兼容表 Minor；仅有脚本模块碰撞的项降为 watch，不纳入更新顺序
  - 更新顺序：按批次「诊断与前置框架 → 脚本核心 `.ts4script` → UI 与玩法包 → 外观 CC」，同批内必坏优先；层级按扩展名、文件名与兼容表分类推断并注明依据
  - 版本基线：`--record-state` 记录当前游戏版本到 `_repair_master/patch_state.json`，下次自动标出「旧 → 新」的版本变化；同步检查 `Options.ini` 的模组开关并警告
  - 支持 `--diagnostics <目录>` 复用已有扫描结果快速复检；`--out` 禁止指向 Mods 内
  - 兼容表按文件名匹配（精确 → 去扩展名 → 宽松归一化），写死扩展名的条目不会跨类型误配；未收录只计数并明确提示「不代表没问题」
- 修复 `common.read_text` 解码顺序：先按 BOM / UTF-8 / GBK，再按含 NUL 字节判定 UTF-16，避免把 UTF-8 中文 CSV 误当 UTF-16 解码成乱码
- 修复 `GameVersion.txt` 含 `\x00` 脏字节时版本号带脏字符的问题，改为按版本号正则提取
- SKILL.md 增加「补丁日一键体检闭环」章节与触发词（补丁日 / 更新后体检 / 一键体检 / patch day / 必坏清单 / 更新顺序）；README 同步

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
