# 模拟人生4·崩溃·冲突·万物归位·超级无敌修理大师

> `sims4-mod-doctor` — The Sims 4 Mod Doctor Agent Skill

一个面向《模拟人生4》的 Agent Skill：把 Mods 文件夹、报错日志和诊断工具统一调度起来，回答「怎么装、为什么坏、怎么修」，让游戏回到能正常运行的状态。**只管维修与问答，不做站点导购。**

---

## 核心能力

| 能力 | 说明 |
|---|---|
| 找 mod | 用户点名或提需求时按需联网检索，返回候选表（名称 / 作者 / 官方发布页 / 适配补丁 / 依赖 / 本机现状）；不内置站点清单、不代下 |
| 装前预检 | 只读检查待装文件：DBPF/脚本容器完整性、未解压压缩包、同名与疑似新旧版、层级越界，给出 block / warn / ok 与建议安装路径 |
| 补丁日体检 | 一条命令合并 BE 报错、Sieve 扫描与用户自备的兼容状态表：给出必坏清单（L0）、可能坏（L1）、按「前置框架 → 脚本核心 → UI/玩法包 → 外观 CC」排好的更新顺序，并检测游戏版本变化与模组开关状态 |
| 环境探测 | 自动识别重定向后的用户数据目录、游戏版本、`Options.ini` 开关、`Resource.cfg` 加载层数、Mods / Tray / 存档规模 |
| 证据解析 | 解析 Better Exceptions 的 Full / UI HTML 报告，以及 `lastException*.txt` / `lastUIException*.txt` XML |
| 静态体检 | 调用 Sims 4 Mod Sieve 做健康检查、重复文件、TGI 资源重叠、脚本模块碰撞、日志调用栈归因 |
| 分级授权 | 合并多源证据，自动生成 L0 致命 / L1 功能受损 / L2 容忍清单，逐等级说明「是否一定要改 / 能不能改」 |
| 安全处置 | 先预览、后确认、再执行；默认 `.off` 原地禁用，删除走回收站且带 SHA-256 校验；全程追加台账可撤回 |
| 知识问答 | 内置安放层级、更新日铁律、前置依赖、报错速查、工具用法与教学话术 |

## 合规与内容中立

- **不主动输出第三方下载站点**：技能文档、脚本和回复不内置站点清单，不主动推荐或粘贴第三方 mod 下载站链接。
- **用户自带内容一律受理**：无论用户从哪里取得、属于什么题材的 mod，只要主动提供文件、路径或报错要求安装/排查/修复，都按同一套流程处理，不审查、不拦截、不评判。
- **按需查询，不主动扩展**：用户明确点名某个 mod 或报错要查资料时，可联网检索其版本、补丁兼容状态或报错含义并答复；只答所问，不借机推送站点导航或下载推荐。
- **站点由用户亲自打开**：需要用户从原发布页取文件时，只提示手动获取，不代替访问、不代下。

这套边界只约束「技能主动输出什么」，**不约束「能修什么」**：诊断、排查、修复能力对所有 mod 完全一致。

## 授权闸门（代码级硬约束）

1. **闸门 0**：开始诊断前先问是否允许只读扫描；拒绝则只做问答。
2. **闸门 1**：诊断完按 L0 / L1 / L2 列清单并说明处置必要性，用户确认范围后先给操作预览，再执行。
3. `scripts/sieve_adapter.py action` 未传 `--confirmed-by-user` 时直接拒绝 `--apply`。授权仅限当前会话，不继承。

## 安装

支持任何遵循 `SKILL.md` 标准的 Agent 平台（WorkBuddy、Claude Code、OpenClaw 等）：

```bash
# 方式一：用户级技能目录
cp -r sims4-mod-doctor ~/.workbuddy/skills/

# 方式二：项目级技能目录
cp -r sims4-mod-doctor <project>/.workbuddy/skills/
```

Windows 上对应 `%USERPROFILE%\.workbuddy\skills\`。

### 依赖工具（可选，按需安装）

| 工具 | 作用 | 来源 |
|---|---|---|
| Better Exceptions | 游戏内运行时报错与 HTML 报告 | `https://www.twistedmexi.com/` |
| Sims 4 Mod Sieve | 核心扫描与安全文件操作执行层 | `https://github.com/stella-wood/Sims4ModSieve/releases/latest` |
| Sims 4 Tray Importer | 存档 / 小人 / 房屋包裹导出导入 | `https://luniversims.com/files/file/73-sims-4-tray-importer/` |
| Sims 4 Studio / s4pe | 批量修复与底层 package 检查 | `https://sims4studio.com/` |

核对发布方提供的 `.sha256` 后再运行任何安装包；技能不会自动下载执行未经验证的 exe。

## 快速开始

```bash
# 1. 环境探测（只读）
python scripts/detect_env.py --json ./env_snapshot.json

# 2. 解析 BE 报告（只读，自动定位用户目录）
python scripts/be_parser.py --json ./be_evidence.json

# 3. 探测已装工具（自动定位 CLI）
python scripts/sieve_adapter.py --probe
python scripts/tool_registry.py scan

# 4. 静态体检（报告放 Mods 目录外）
python scripts/sieve_adapter.py check-health --json-out ./health.json
python scripts/sieve_adapter.py scan-conflicts --json-out ./conflicts.json
python scripts/sieve_adapter.py analyze-logs > ./logs_adapter.json

# 5. 生成 L0/L1/L2 分级授权清单（只读）
python scripts/grade_report.py --diagnostics . --out .

# 6. 文件操作：先预览，取得授权后带 --confirmed-by-user 执行
python scripts/sieve_adapter.py action disable --path "<文件>" --json -
python scripts/sieve_adapter.py action disable --path "<文件>" --apply \
  --confirmed-by-user "用户授权 L1 第 N 项" --json -

# 7. 装前预检（只读）：检查下载到 Mods 外的文件能不能装
python scripts/preflight.py --path "<下载的文件或目录>" --json ./preflight.json

# 8. 补丁日一键体检（只读）：BE + Sieve + 兼容状态表 → 必坏清单与更新顺序
python scripts/patch_day.py --compat "<你导出的兼容表.csv>" --out ./patch_day --record-state
python scripts/patch_day.py --diagnostics ./patch_day --compat "<兼容表.csv>" --out ./patch_day   # 复用已有扫描，快速复检
```

兼容表由用户自行准备（社区补丁兼容表导出的 CSV，或手写 `name,status` 两列）；技能不内置站点清单、不抓取、不代下。

路径覆盖：`--user-dir` / `--game-root` / `--mods-root` / `--cli`，或设环境变量 `SIMS4_SIEVE_CLI`。台账与状态默认写在 `<用户数据目录>\_repair_master\`，**不在 Mods 目录内**。

## 能力边界

- **能修（安装形态）**：层级错位、未解压、重复副本、同 mod 新旧版并存、脚本模块碰撞、缺失前置、缓存污染、S4S 已记录的批量修复项。
- **不能修（内容损坏）**：二进制截断/损坏的 `.package` / `.ts4script`（只能重下）、作者脚本逻辑错误、游戏本体 bug。
- **不能做**：往运行中的游戏进程热插 UI、凭空生成游戏内界面、静态重叠直接断定真实冲突。

## 目录结构

```
sims4-mod-doctor/
├── SKILL.md                       # 触发词、七步闭环、分级阈值、授权闸门、合规边界
├── scripts/
│   ├── common.py                  # 通用环境发现（无硬编码个人路径）
│   ├── detect_env.py              # 环境探测
│   ├── be_parser.py               # BE HTML / lastException XML 解析
│   ├── sieve_adapter.py           # Sieve CLI 封装与执行门禁
│   ├── grade_report.py            # 多源证据合并与分级清单
│   ├── preflight.py               # 装前预检（只读）
│   ├── patch_day.py               # 补丁日一键体检：必坏清单 + 更新顺序（只读）
│   ├── ledger.py                  # 追加式台账与快照
│   └── tool_registry.py           # 外部工具探测与登记
├── references/                    # 工具链、找mod与预检、补丁日体检、报告结构、安放规则、报错速查、问答手册
└── assets/                        # 授权模板、报告模板、工具定义
```

## 免责声明

本技能为社区维修辅助工具，与 Electronic Arts / Maxis 无隶属关系。修改 Mods 前请自行备份存档与 Tray；任何文件操作以用户明确授权为准。使用第三方 mod 与工具的风险由用户自行承担。

## License

MIT — 见 [LICENSE](LICENSE)。

---

## English Summary

`sims4-mod-doctor` is an agent skill for The Sims 4 mod maintenance: environment discovery, Better Exceptions / LastException parsing, Sims 4 Mod Sieve orchestration, a one-shot patch-day check (BE + Sieve + user-supplied compatibility table, producing a must-fix list and an update order), L0/L1/L2 severity grading, a two-stage authorization gate (no file changes without explicit consent), preview-then-apply with SHA-256 guarded operations, and an append-only rollback ledger. It is **content-neutral**: it never promotes or links third-party download sites, but handles any mod the user brings for diagnosis, installation or repair with the exact same workflow. License: MIT.
