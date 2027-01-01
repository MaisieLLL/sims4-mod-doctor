# 安放位置、层级与版本规则

## 目录与层级

- 用户数据目录可能被重定向。一律用 `scripts/detect_env.py` 自动探测（Windows 注册表 `Personal` + 常见文档目录名），不要假定在 `C:\Users\<user>\Documents`；需要时传 `--user-dir`。
- `.ts4script`：**只能放在 Mods 根目录或 1 层子目录**，更深游戏读不到。BE 官方要求同样是 1 层内。
- `.package`：按 `Mods\Resource.cfg` 的 `PackedFile` 规则，实际允许层数以 `detect_env.py` 输出的 `resource_cfg.max_package_depth` 为准（常见配置为 5 层）。
- Tray 文件（`.trayitem` / `.householdbinary` / `.blueprint` / `.hhi` / `.sgi`）放 `Tray\`，**不放 Mods**。同一 Tray 物件的所有文件必须成套。
- 不要在 Mods 里再套一层 `Mods` 文件夹；Mods 里的 `.zip` / `.rar` / `.7z` 压缩包必须解压后把压缩包移出。

## 更新日铁律

1. EA 每次更新会自动关闭模组开关。先查 `Options.ini` 的 `modsdisabled` 与 `scriptmodsenabled`，重勾后**重启游戏，不要先存档**——带模组关掉的状态存档会让小人变光头、丢衣服，且回退档也救不回来。
2. 优先更新 `.ts4script`、功能、CAS、UI 类 mod；装扮类 `.package` 一般不随补丁失效。
3. 用 BE 的 Patch Day 扫描 + 社区补丁兼容状态表预筛，再进游戏验证。
4. 清理缓存 `localthumbcache.package` 前先备份；改 Mods 后清缓存可消旧缩略图/色票。
5. 移除 CC 不会删除小人，但存档中引用该 CC 的物品会消失。先导出包裹再动。

## 修复能力边界

- **可修（安装形态）**：层级错位、未解压、重复副本、同 mod 新旧版并存、脚本模块碰撞、缺失前置、缓存污染、S4S 已记录的 Batch Fix 问题、汉化/兼容性补丁错配。
- **不可修（内容损坏）**：截断或损坏的 `.package` / `.ts4script` 二进制、作者脚本逻辑错误、游戏本体 bug。只能重下或停用。
- **冲突判定**：静态 TGI 重叠只是候选。汉化补丁覆盖 STBL、recolor 依赖原 mesh、兼容性补丁覆盖原文件都是**故意覆盖**，不能当冲突删。

## 常见前置依赖类型

脚本注入器、核心库、主框架 mod、共享工具库都属于前置依赖。删核心库会让一串依赖它的 mod 同时报错，先查依赖再删。用户自带 mod 的依赖判断以报错日志、BE 报告与 mod 自带说明为准。
