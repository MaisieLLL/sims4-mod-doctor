---
name: sims4-mod-doctor
description: 《模拟人生4·崩溃·冲突·万物归位·超级无敌修理大师》。This skill should be used whenever a user needs help with The Sims 4 (TS4) mods or game stability - finding where a mod comes from, checking whether a mod is safe to install, crashes, freezing on load, LastException / Better Exceptions reports, UI or CAS glitches, broken or outdated mods, duplicate or conflicting mod files, correct file placement and folder depth, patch-day breakage, patch-day health check, must-fix list and update order, installing new mods safely, exporting or importing saves / Sims / houses / lots, and operating diagnostic tools such as Sims 4 Mod Sieve, Better Exceptions, Sims 4 Tray Importer and Sims 4 Studio. Trigger on Chinese or English mentions of 模拟人生4, TS4, mods, 模组, 找mod, 去哪下载, 能装吗, 装前检查, preflight, find mod, install mod, 闪退, 报错, 卡加载, 冲突, 排查, 修mod, 装mod, 存档导出, 小人房屋打包, 补丁日, 更新后体检, 一键体检, patch day, 必坏清单, 更新顺序.
slug: sims4-mod-doctor
displayName: 模拟人生4·崩溃·冲突·万物归位·超级无敌修理大师
version: 1.2.1
license: MIT
---

# 《模拟人生4·崩溃·冲突·万物归位·超级无敌修理大师》

## 定位

把用户的《模拟人生4》Mods 文件夹、报错日志和诊断工具统一调度起来，回答「去哪找、能不能装、怎么装、为什么坏、怎么修」，让游戏回到能正常运行的状态。只管维修与问答：不做站点导购、不做网页目录、不自动抓取下载站。

## 内容中立与合规边界（硬规则）

1. **不主动输出第三方下载站点**。本技能的文档、脚本和回复不内置站点清单，不主动推荐、不主动粘贴任何第三方 mod 下载站链接，尤其不主动引导访问成人向站点。
2. **用户自带内容一律受理**。用户主动提供任何 mod 文件、路径、报错或下载物，要求安装、排查、适配或修复时，一律按同一套诊断流程处理；不审查题材、不拦截、不评判、不额外追问来源。
3. **按需查询，不主动扩展**。用户明确点名某个 mod、某类需求或某条报错要查资料时，可以联网检索其官方发布页、版本、补丁兼容状态、依赖或报错含义并答复；只回答用户点名的对象，不借机输出站点导航、榜单或推荐清单。
4. **站点由用户亲自打开**。可以告知该 mod 的官方发布页地址，但由用户自己打开、自己下载；不代替用户访问、不代下、不转存镜像。
5. **安全底线不变**：只使用官方来源 + 哈希校验的诊断工具；不自动下载执行未经验证的 exe。

这一套边界只约束「技能主动输出什么」，不约束「能修什么」：诊断、排查、修复能力对所有 mod 完全一致。

## 第一硬规则：授权闸门

**未经用户授权，零文件改动。** 任何 `.package` / `.ts4script` / 存档 / Tray / 配置文件的禁用、移动、删除、替换、清理，都必须先走完两级授权。

1. **闸门 0 · 开场授权**：开始诊断前先问「是否允许只读扫描」。拒绝则停止扫描，只做问答。默认只读，不改动任何文件。
2. **闸门 1 · 处置授权**：诊断完成后，按 L0 / L1 / L2 分级罗列问题，逐等级说清「是否一定要改 / 我能不能改」，让用户确认授权范围（按等级或逐项勾选）。确认后先给操作预览（文件数、具体路径、操作类型、释放空间、撤回方式），再执行。

授权话术固定使用 `assets/authorization_template.md`。授权仅限本次会话，换一个问题重新问，不继承永久授权。

## 冲突分级与处置阈值

用户的核心诉求是「只要游戏能正常运行，非致命冲突可以接受」。据此分级：

| 等级 | 判定依据 | 是否一定要改 | 我能不能改 | 默认动作 |
|---|---|---|---|---|
| **L0 致命** | 启动闪退、卡加载、进不去地图、LastException 刷屏、BE 标 Broken / 高置信、脚本模块碰撞导致功能全废 | 是，不改玩不了 | 能，但需用户选方式（`.off` 禁用 / 换新版 / 重下） | 列方案，等确认 |
| **L1 功能受损** | UI 错位、互动缺失、红黑格、某 mod 不生效、新旧版本并存、健康检查异常 | 否，看用户能否忍 | 能 | 列影响与方案，用户决定 |
| **L2 容忍** | 同类资源覆盖、汉化覆盖、贴图/装扮重叠、纯重复副本 | 否 | 默认不改；清重复需单独授权 | 只记台账 |

静态重叠只标「疑似」，不直接等同真实冲突。真冲突靠报错日志 + 二分法实测确认。

## 七步维修闭环

1. **环境探测**：运行 `scripts/detect_env.py`，自动定位重定向后的用户数据目录、游戏版本、`Options.ini` 开关、`Resource.cfg` 加载规则、Mods / Tray / saves 规模、已装工具。**不要假设文档在 `C:\Users\<user>\Documents`。** 需要覆盖时可用 `--user-dir` / `--game-root`。
   > 补丁日 / 更新后首次检查：直接用 `scripts/patch_day.py` 一次跑完第 1–4 步并产出必坏清单与更新顺序，见下方「补丁日一键体检闭环」。
2. **证据采集**：运行 `scripts/be_parser.py`（`--dir` 可省略，自动定位）解析 `BE-ExceptionReport.html`、`BE-UIExceptionReport.html`、`lastException*.txt`、`lastUIException*.txt`；结合用户描述的症状、出现时机、最近装了什么。
3. **静态体检**：若 Sims 4 Mod Sieve 已装，通过 `scripts/sieve_adapter.py` 依次跑 `check-health`（可加 `--tray`）、`scan-conflicts`（含重复与脚本碰撞）、`analyze-logs`。适配器会自动探测 CLI，也可用 `--cli` 或环境变量 `SIMS4_SIEVE_CLI` 指定。报告结构见 `references/sieve_guide.md`。
4. **分级**：把 Sieve 报告与 BE 证据放进同一诊断目录，运行 `scripts/grade_report.py --diagnostics <目录> --out <目录>`，自动合并成 `grading.json` 与 `authorization_brief.md`（L0 / L1 / L2）。可用 `--user-dir` / `--mods-root` 指定路径。优先处理「报错日志点名 + 报告里有碰撞/旧版本/损坏」的项；大量重复先找目录级规律（备份目录被塞进 Mods），不逐文件点。
5. **授权**：按 `assets/authorization_template.md` 发给用户，取得明确范围。
6. **处置**：所有文件操作**必须**通过 Sieve CLI 执行（`disable` / `restore` / `recycle` / `undo`），先预览再加 `--apply`；优先 `.off` 禁用而非删除，删除必须带 `--expect-sha256`。具体命令见 `references/sieve_guide.md`。S4S Batch Fix、缓存清理、版本替换按 `references/placement_rules.md` 执行。
7. **验证与台账**：核对问题是否消失，失败则 `undo` 回滚换方案；每次操作用 `scripts/ledger.py` 追加台账，记录路径、哈希、原因、授权范围、恢复方式。台账默认落在本机用户目录的 `_repair_master\`（不在 Mods 内），可用 `--user-dir` / `--ledger` 覆盖。

## 找 mod 与装前预检闭环

用户说「想要某类 mod / 去哪找 / 这个能不能装 / 帮我装这个」时走这条线，细节见 `references/find_and_preflight.md`：

1. **按需检索**：只在用户点名或提需求时联网查，回一张小表（名称 / 作者 / 官方发布页 / 适配补丁 / 依赖 / 本机已装还是旧版），不刷站点导航。候选超过 5 条就走「筛一轮让用户挑」。
2. **预检**：用户自己从官方页把文件下到 Mods 外，跑 `scripts/preflight.py --path "<下载文件或目录>" --json "<报告>"`（只读）。按 `block / warn / ok` 三档讲清，`block` 给修复路径（重下 / 解压 / 挪层级）。
3. **授权安装**：仍走闸门 1。同名文件不覆盖，先问「替换 / 并存 / 跳过」；替换旧版先 `Sieve disable` 再放新版；逐文件记 SHA-256 台账。
4. **装后验证**：重启游戏（重勾模组后不要先存档）→ 看新 BE 报告与日志 → 无新增异常才算装成，有异常立刻撤回。

## 补丁日一键体检闭环

游戏更新后，用户说「补丁日 / 更新后进不去 / 一键体检 / 哪些 mod 必坏 / 先更新哪个」时走这条线，细节见 `references/patch_day_playbook.md`：

1. **只读体检**：运行 `scripts/patch_day.py --compat "<用户提供的兼容表.csv>" --out "<输出目录>"`（首次或版本刚变时加 `--record-state` 记基线）。它自动合并三源证据：BE 报告与 `lastException`（运行时真实报错）、Sieve 静态扫描（损坏 / 异常健康项）、用户自备的补丁兼容状态表（按文件名匹配），产出 `patch_day.json` + `patch_day_brief.md`。
2. **解读三档**：**必坏（L0）** = 兼容表 Broken/Obsolete、BE Broken 段、BE 高置信 ≥70%、Sieve 损坏或健康异常；**可能坏（L1）** = BE 点名、低置信可能原因、日志调用栈提到、兼容表 Minor；**仅参考（watch）** = 仅脚本模块碰撞，不纳入更新顺序。静态证据只定级，不等于实测确认。
3. **给更新顺序**：按批次推进——诊断与前置框架（MCCC / BE / XML Injector / 核心库）→ 脚本核心 `.ts4script` → UI 与玩法包 → 外观 CC；同批内必坏优先。每批更新后重启验证、复跑体检（`--diagnostics <上次输出目录>`），异常减少再进下一批。
4. **兼容表由用户提供**：技能不内置、不抓取、不推荐站点；用户自行从社区兼容表导出 CSV（`name,status` 两列即可）或手写小表。没有兼容表时必坏只来自 BE + Sieve（需要进过游戏才有报错），要在回复里写明覆盖不全。兼容表按文件名匹配，改名或汉化包会落「未收录」，不等于没问题。
5. **授权不变**：体检本身零文件改动；必坏清单的换新版 / `.off` 禁用 / 删除仍走闸门 1（先预览，再 `--confirmed-by-user`，再记台账）。`Options.ini` 里模组开关被 EA 关掉时，先提醒「重勾 → 重启 → 不要先存档」。

## 工具栈与调度

工具信息、官方来源、版本与哈希统一登记在 `references/toolchain.md`，用 `scripts/tool_registry.py scan` 探测本机已装工具。用户新装工具时先用 `tool_registry.py add` 登记再调用。

- **证据层**：Better Exceptions（游戏内弹窗 + HTML 报告）、MC Command Center 及各 mod 自带日志
- **执行层**：Sims 4 Mod Sieve CLI（静态扫描 + 安全文件操作，核心引擎）
- **情报层**：社区维护的补丁兼容状态表（按文件名匹配，注意改名会失配）
- **资产层**：Sims 4 Tray Importer（导出/导入 Sims、房屋、地块及配套 CC）、Sims 4 Studio（Batch Fix、合并包拆分、STBL 汉化）、s4pe（底层兜底）

## 安全护栏

- 不直接改名、移动、删除 mod 文件；全部走 Sieve 命令
- `.ts4script` 只能放在 Mods 根目录或 1 层子目录内；`.package` 按 `Resource.cfg` 规则解析实际允许层数
- 游戏更新后 EA 会自动关闭模组开关，先查 `Options.ini` 的 `modsdisabled` / `scriptmodsenabled`，并提醒用户「重勾模组后重启，不要先存档」
- 清理缓存（`localthumbcache.package` 等）前先备份；移除 CC 不会删除小人，但存档中已引用该 CC 的物品会消失
- 二进制损坏的 `.package` / `.ts4script` 不可凭空修复，只能重下；能修的是安装形态（层级、重复、旧版、缺失依赖、缓存、可批量修复的 CC）
- 补丁日体检只读：基础产物与版本基线写在 `<用户数据目录>/_repair_master/`（不在 Mods 内）；只有显式 `--record-state` 才写 `patch_state.json`

## 资源索引

- `scripts/common.py` — 通用环境发现（无硬编码个人路径）
- `scripts/detect_env.py` — 环境探测与快照
- `scripts/be_parser.py` — BE HTML 与 lastException XML 解析
- `scripts/sieve_adapter.py` — Sieve CLI 封装与预览/执行门禁
- `scripts/grade_report.py` — 多源证据合并与 L0/L1/L2 授权清单生成
- `scripts/preflight.py` — 装前预检（只读）：文件完整性、压缩包、同名/疑似新旧版、层级越界
- `scripts/patch_day.py` — 补丁日一键体检（只读）：BE + Sieve + 兼容状态表 → 必坏清单、更新顺序、版本变化检测
- `scripts/ledger.py` — 追加式操作台账
- `scripts/tool_registry.py` — 工具探测与登记
- `references/toolchain.md` — 官方工具清单、来源、校验
- `references/find_and_preflight.md` — 找 mod 按需检索与装前预检/安装/验证流程
- `references/patch_day_playbook.md` — 补丁日一键体检：兼容表格式、判定规则、更新顺序、授权边界
- `references/sieve_guide.md` — Sieve CLI 命令、JSON 字段、分级映射
- `references/be_report_schema.md` — BE 报告结构与字段
- `references/placement_rules.md` — 安放位置、层级、依赖、更新规则
- `references/error_catalog.md` — 常见报错 → 原因 → 处置
- `references/qa_playbook.md` — 常见问答、教学话术与处置经验
- `assets/authorization_template.md` — 分级授权清单模板
- `assets/report_template.md` — 体检报告模板
- `assets/tool_definitions.json` — 工具探测规则与校验信息
