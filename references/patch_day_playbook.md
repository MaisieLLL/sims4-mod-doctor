# 补丁日一键体检（Patch-Day Check）

游戏刚更新完、或想一次看全「哪些 mod 必坏、按什么顺序更」时走这条线。
只读体检：`scripts/patch_day.py` 不移动、不改名、不删除任何 mod 文件。

## 什么时候触发

- 用户说「游戏刚更新 / 补丁日 / 更新后进不去 / 更新后 mod 全没了 / 帮我做一次补丁日体检 / patch day」
- 用户问「哪些 mod 坏了要先换 / 先更新哪个 / 更新顺序 / 必坏清单」
- 用户拿来一份社区兼容状态表（CSV/JSON）要跟本机 Mods 对照

这不是替代七步闭环：体检只产出「必坏清单 + 更新顺序 + 授权选项」，真正动手（`.off`、换新版、删除）仍走**两级授权 → 预览 → 执行 → 台账**。

## 一键命令

```bash
# 最常用：自动定位用户目录 / Mods / Sieve，自己跑 BE + Sieve，再对照兼容表
python scripts/patch_day.py --compat "<用户导出的兼容表.csv>" --out "<输出目录>"

# 首次跑（或游戏更新完）加上 --record-state：记下当前游戏版本当基线
python scripts/patch_day.py --compat "<兼容表.csv>" --record-state

# 不重新扫描，复用上次诊断目录（很快，适合每批更新后的复检）
python scripts/patch_day.py --diagnostics "<上次输出目录>" --compat "<兼容表.csv>"
```

输出目录默认 `<用户数据目录>/_repair_master/patch_day/`，**禁止指向 Mods 内**（脚本会拒绝）。产出两个文件：

| 文件 | 内容 |
|---|---|
| `patch_day.json` | 结构化结果：`game` 版本与变化、`sources` 数据源、`findings`（必坏/可能坏/仅参考）、`update_order`（分批 + 顺序）、`unmatched_refs`、`compat.stats` |
| `patch_day_brief.md` | 给人看的中文简报：必坏清单、可能坏清单、更新顺序、兼容表统计、待确认授权范围、补丁日铁律 |

参数：

| 参数 | 说明 |
|---|---|
| `--compat <CSV/JSON>` | 兼容状态表，可重复。**用户自己提供的文件**；技能不代下、不访问站点 |
| `--diagnostics <目录>` | 复用已有 `be_evidence.json` / `conflicts.json` / `health*.json` / `logs*.json`，缺的部分才现场跑 |
| `--record-state` | 把本次游戏版本写入 `<用户数据目录>/_repair_master/patch_state.json`，供下次对比；不加则不写 |
| `--out <目录>` | 输出目录，默认 `_repair_master/patch_day` |
| `--no-sieve` | 不调用 Sieve CLI（只靠 BE + 兼容表） |
| `--no-brief` | 只写 JSON |
| `--user-dir` / `--mods-root` / `--cli` | 覆盖自动探测 |

实时模式在本机实测约 25 秒（Sieve 有哈希缓存时）。

## 兼容状态表怎么来

**技能不内置、不抓取、不推荐站点。** 用户自己打开常用的社区兼容表导出 CSV；或者手写一个两列小表：

```csv
name,status
Tmex-BetterExceptions.ts4script,Updated
TURBODRIVER_WickedWhims_Scripts.ts4script,Broken
Basemental Drugs.package,Broken
NisaK_Wicked_Perversions.ts4script,Minor Issue(s)
```

- 列名容错：`name/mod/file/filename/模组名/文件名/名称`、`status/state/兼容状态/状态`、`updated/最后更新`、`notes/备注`、`category/分类`、`link/链接`；分隔符支持 `,` `;` TAB；编码 UTF-8 / UTF-8 BOM / UTF-16 / GBK。
- 无表头时：第 1 列当名称、第 2 列当状态。
- JSON 也接受：`[{"name": "...", "status": "Broken"}]` 或 `{"mods": [...]}`。
- 状态归一：
  - **broken**：Broken / 失效 / 必坏 / 不可用 / incompatible …
  - **obsolete**：Obsolete / 停更 / 过时 / 废弃 …
  - **minor**：Minor Issue(s) / 小问题 / 部分可用 …
  - **updated**：Updated / 可用 / 正常 / 已更新 …
  - **unknown**：Unknown / 未收录 / 空白
- 匹配顺序：**basename 精确 → 去扩展名同名 → 宽松归一**（去前导 `!`、括号内容、空格/下划线差异、尾缀 `CHS/CHT/CN/汉化` 等）。兼容表条目**写了扩展名就只匹配该扩展名**（避免 `X.package` 误配 `X.ts4script`）。
- 对不上就是「未收录」，**不代表没问题**：改名、汉化包、表里没覆盖都会落这里。简报里会给出未收录数量。

## 判定规则（证据 → 等级）

| 证据 | 来源 | 强度 |
|---|---|---|
| 兼容表标 Broken / Obsolete | compat | 强 → **必坏** |
| BE 报告 `Broken Mods` 段列出该文件 | be_broken | 强 → **必坏** |
| BE `Possible Cause` 置信度 ≥ 70% | be_possible_cause | 强 → **必坏** |
| Sieve `damaged_file`（损坏） | sieve_damaged | 强 → **必坏** |
| Sieve 健康检查 `severity=abnormal` | sieve_abnormal | 强 → **必坏** |
| BE `Mods Explicitly Mentioned` 点名 | be_mentioned | 中 → **可能坏** |
| BE `Possible Cause` 置信度 < 70% | be_possible_cause | 中 → **可能坏** |
| `lastException` 调用栈提到（Sieve `analyze-logs`） | be_log | 中 → **可能坏** |
| 兼容表 Minor | compat | 中 → **可能坏** |
| 仅 Sieve 脚本模块碰撞（`script_collision`） | sieve_script_collision | 仅参考 `watch`，**不进更新顺序** |

规则：

- 有任一「强」证据 → `must_fix`（简报里对应 L0：必须处理，不改会报错/玩不了）。
- 否则有「中」证据 → `maybe`（L1：不一定改，先看有没有新版）。
- 只有脚本碰撞 → `watch`：长期存在的共享模块同名碰撞（多数是作者打包惯例），与补丁无直接因果，**不要因此单独禁用**。
- 未在 Mods 里找到对应文件的引用（如游戏内部 `.py` 模块、已删 mod 残留）→ `unmatched_refs`，只提示不判级。`be_mentioned` 里的游戏内部 `.py` 会被过滤，避免噪音。

## 更新顺序怎么排

**先按批次，批内必坏优先：**

| 批次 | 层级（tier） | 判别线索 | 装载物 | 为什么 |
|---|---|---|---|---|
| 第 1 批 | framework（诊断与前置框架） | 文件名含 MCCC / MC Command / Better Exceptions / XML Injector / Shared Library / lot51_core / core library / injection 等；或兼容表 `category` 标 framework | Tuning/脚本库 | 被大量 mod 依赖；旧版前置会让后面所有报错失真 |
| 第 2 批 | script（脚本核心） | `.ts4script` 且非框架 | 功能/玩法大修脚本 | 补丁日失效最多的就是这一层 |
| 第 3 批 | ui / gameplay（UI 与玩法包） | `.package`；文件名含 ui / cas / hud / menu / panel… 归 UI，其余归玩法 | UI 调整、玩法调参、职业/互动/特征 | 多数是内容覆盖，坏一眼能看出来 |
| 第 4 批 | cc（外观 CC） | `.package` 且文件名含 hair / top / dress / shoes / skin / makeup / furniture / recolor… | 发型、服装、家具 | 一般不随补丁失效，可不动 |

- 批内排序：`must_fix` 在 `maybe` 前 → 强证据数多在前 → 名字排序。
- 兼容表若有 `category` 列，优先采信该分类（framework / script / ui / cc / gameplay 及中文对应）。
- 层级是**推断值**，仅供排序；简报与 JSON 都带 `tier_reason`，拿不准时如实告诉用户「按批次处理即可」。
- 同一 mod 的 `.ts4script` 与配套 `.package` 会各自成为一项；它们通常同批或相邻，按名字一起找新版。

**每批更新后的验证**：重启 → 看新 BE 报告 / `lastException` 是否还有同一处报错 → 重新跑 `patch_day.py --diagnostics <上次输出目录>`（或 Sieve 扫描）→ 异常减少再下一批；无改善立即回滚这一批。

## 版本变化检测与基线

- 基线文件：`<用户数据目录>/_repair_master/patch_state.json`（只在 `--record-state` 时写；不写 Mods，不改游戏配置）。
- 首次无基线：简报写「首次体检，建立基线」。
- 基线版本 ≠ 当前 `GameVersion.txt`：`version_changed = true`，简报第一行直接写「旧 → 新（检测到版本变化）」。
- `GameVersion.txt` 含 `\x00` 脏字节时按版本号正则提取，不会把脏字符带进报告。
- 同时检查 `Options.ini` 的 `modsdisabled` / `scriptmodsenabled`；若模组开关被 EA 关掉，简报顶部直接给警告：**先重勾 → 重启 → 不要先存档**。

## 必坏清单与授权（合规铁律）

- 体检**只读**。脚本内没有任何移动/改名/删除代码；所有改动必须另走 `sieve_adapter.py action ...`（先预览，再 `--confirmed-by-user`）。
- 简报的「需要你确认的授权范围」给四个选项：按顺序处理全部必坏 / 只禁用不替换 / 必坏+可能坏 / 全部不动只要报告。
- 必坏项的处置优先级：**换新版 > `.off` 禁用 > 删除**；删除必须 `recycle --apply --expect-sha256`。
- 换新版到位前先 `.off` 让游戏能跑；新版放回时先过 `preflight.py`，再逐文件记台账。
- 不要因为兼容表标 Broken 就直接删：先 `.off`；确认新版或替代后再决定是否回收。
- 兼容表里的 `link` 字段只存在 JSON 里作回显，简报不输出第三方链接；用户点名要发布页时才答复。

## 对用户怎么汇报

先给结论，再给清单，最后给授权选项；不要贴完整 JSON。

1. 一句结论：`必坏 X 个 / 可能坏 Y 个 / 仅参考 Z 个`，并说明游戏版本是否变化、模组开关状态。
2. 必坏清单（表格：文件 / 层级 / 依据 / 兼容表状态 / 建议动作）。
3. 更新顺序：直接给「第 1 批先更这几项 → 第 2 批 …」，说明批次逻辑一句话。
4. 没提供兼容表时，明确说「必坏只来自 BE + Sieve，只有进过游戏才会出现；想提前筛，请导出兼容表 CSV 给我」。
5. 兼容表未收录数量要说清「不等于没问题」；`unmatched_refs` 说清可能原因。
6. 授权：逐等级说清「是否一定要改 / 我能不能改」，让用户选范围；授权前不动任何文件。
7. 操作后：台账记录 + 复检结果 + 如何撤回（`Sieve restore --all` / `disable` 的 `.off` 改回原名）。

## 边界与常见坑

- 静态证据不能证明「运行一定崩」；真冲突仍靠 BE 报告 + 日志 + 二分法实测。
- BE 报告/日志可能是补丁前的旧文件：看 `exception_date` / `game_version`；旧报告只能当线索，不能当补丁后结论。
- `script_collision` 很多是作者内嵌同名共享模块（如 `injector`、`PublicUnlock`），不能因为碰撞就禁；放 `watch` 不排进更新顺序。
- 兼容表按文件名匹配：改名、汉化包（`!X_CHS_CHT`）、合集包（内部文件名与表不同）都会落「未收录」。
- 「兼容表有、本机没装」单独列出，不参与必坏判定。
- Sieve 不在：`--cli` 或 `SIMS4_SIEVE_CLI` 指定；仍缺失时体检仍给 BE + 兼容表结论，并在简报里注明静态扫描缺失。
- 输出目录绝不能放在 Mods 内（脚本自动拒绝），中间报告放在 `_repair_master/patch_day`。
- `--record-state` 写的是体检自己的基线文件，不属于 mod 改动；不传就不写。
