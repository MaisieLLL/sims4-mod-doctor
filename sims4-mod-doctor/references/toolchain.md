# 工具链与来源

工具定义与探测规则见 `assets/tool_definitions.json`，用 `scripts/tool_registry.py scan` 探测本机已装工具。

## 安装与校验规则

1. 只从官方来源获取工具；不自动下载执行未经验证的 exe。
2. 有 `.sha256` 发布文件的必须核对哈希后再运行。
3. 下载受网络环境影响时，优先由用户从官方源手动取回，skill 负责校验与调度。
4. 用户后续装了新工具，用 `tool_registry.py add` 登记，再纳入调度。
5. 不主动输出第三方 mod 下载站点清单；用户点名查询时按需检索，站点由用户自行打开。

## 工具分层

| 层 | 工具 | 职责 | 不可替代性 |
|---|---|---|---|
| 证据 | Better Exceptions | 游戏内实时异常、UI 报告、冲突扫描、Patch Day 扫描 | 唯一能拿到运行时调用栈归属 |
| 证据 | MCCC / 各 mod 自带日志 | 补充脚本行为线索 | 特定 mod 内部状态 |
| 执行 | **Sims 4 Mod Sieve** | 重复/冲突/脚本碰撞/健康检查/日志整理 + 安全禁用/回收站/撤回 | 自带 AI-GUIDE 与安全边界，核心引擎 |
| 情报 | 社区补丁兼容状态表 | 按文件名匹配 Updated / Broken / Minor Issue(s) / Obsolete / Unknown | 开游戏前就能筛必坏项；改名会失配 |
| 资产 | Sims 4 Tray Importer | 导出/导入 Sims、房屋、地块与配套 CC，查缺失 CC | 原生 Tray 文件的 CC 依赖解析 |
| 修复 | Sims 4 Studio | Batch Fixes、合并包拆分、package 检查、STBL 编辑 | 针对已记录补丁问题的批量修复 |
| 兜底 | s4pe | 底层 DBPF 查看/编辑 | 前两者打不开时 |

## 安全排除规则

- 来源不明、无哈希校验、由非官方渠道分发的 exe 一律不安装、不执行。
- BE 也不能替代 CC 全量体检：它不查重复文件、损坏 Mesh、缺失依赖、高面数或所有过期 CC。
