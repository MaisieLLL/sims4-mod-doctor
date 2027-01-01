# Better Exceptions 报告结构

由 `scripts/be_parser.py` 解析。生成位置：用户数据目录根目录（由 `detect_env.py` 自动定位）。

## BE-UIExceptionReport.html

- 页头：`Better Exceptions UI Exception Report vX.Y`
- 黑色表头行：`Detection Type: ALL` 或 `BROKEN UI Mods` + 声明「不保证列出的 mod 已损坏」
- 表格：`UI Mod File Name | Date`，路径相对 Mods 目录
- 底部：`Found N UI Mod out of M total files in X seconds`
- 折叠区 `Diagnostic Info` → `Formatted UI Exception` 内嵌 XML `<report>`：`version`、`sessionid`、`type`、`sku`、`createtime`、`buildsignature`、`categoryid`、`desyncdata`

**判读铁律**：`ALL` 表示 BE 没锁定元凶，只列出全部 UI mod；不能直接断定它们坏了。典型错误如 `TypeError: Error #1009: Cannot access a property or method of a null object reference`，需配合 Sieve 与二分法定位。

## BE-ExceptionReport.html（Full Report）

- `Exception Summary` 表：`Exception Date`、`Game Version`、`Category ID`、`Recommended Action`、`Possible Cause` + `Confidence: N%`、`Reason`、各脚本 mod 版本字段、`Mod Count`
- 折叠节：`⚠️ Broken Mods ⚠️`（Invalid Tuning Mods / Invalid Script Mods / Duplicate Mods / Invalid Object CC / Junk Files）、`Missing Packs`、`Last Interaction`、`Active Sim's Traits`、`Mods Explicitly Mentioned in Exception`、`All Loaded Script Mods`、`All Package Mods`、`Recent Tuning Logs`、`Help & Resources`、`Formatted LastException`、`Exception Attributes`、`Raw LastException`
- Broken Mods 各小节若显示 `Good news!` 即无异常；`Junk Files` 通常是脚本 mod 被误解压出来的非 mod 文件。
- 置信度低（<70%）只作优先检查线索，不作结论。

## lastException*.txt / lastUIException*.txt

XML `<report>` 同上述字段，`<desyncdata>` 为堆栈或错误正文。BE 安装后会在 XML 前附 `<BetterExceptions>` 节点（`BEversion`、`WasBlank`、`TuningLoadFinished`、`BadObjectCC`、`Advice`）。

## 与 Sieve `analyze-logs` 配合

Sieve 会把调用栈经过的脚本对到具体 `.ts4script`；若日志版本旧于当前游戏版本，标为「更新前的旧报错」，先问用户更新后是否仍出现。
