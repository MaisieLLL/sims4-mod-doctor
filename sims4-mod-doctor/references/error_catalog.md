# 常见报错与处置速查

只作线索，不跳过证据采集与分级授权。

| 症状 / 报错 | 常见原因 | 证据与处置方向 |
|---|---|---|
| 启动闪退 / 卡加载进度条 | 过期 `.ts4script`、脚本模块碰撞、损坏 package、旧版大型合并包 | `BE-ExceptionReport.html` Broken Mods + `analyze-logs` + Sieve `scan-conflicts`；先 `.off` 禁用命中项 |
| `TypeError: Error #1009: Cannot access a property or method of a null object`（UI 报告） | 某个 UI mod 在界面初始化时取空对象；BE 常给 `Detection Type: ALL` | 查 `BE-UIExceptionReport.html` 候选，配合 Sieve 看哪些是新旧版或近期改动；二分验证，别一次全删 |
| `AttributeError: 'NoneType' object has no attribute 'category'` | 补丁改动导致调参/行为树失效，常见于职业、buff、loot 类 mod | 看 `Possible Cause` 与置信度；查兼容状态，换新版或停用 |
| `ImportError` / `script-pyc-python-mismatch` | `.ts4script` 与游戏 Python 版本不符、层级过深 | `check-health` 报 `script_not_loadable`；确认 1 层内并重下对应版本 |
| 人物红黑格 / 色条 / 图标错位 | 装扮 CC 损坏或缺 mesh；头发边缘色条也可能是画质过低/笔电模式 | 用 BE「Locate Outfit CC」或 S4TI 查该小人用的 CC；先调高画质排除渲染问题 |
| 游戏更新后全部 mod 消失 | EA 自动关闭模组开关 | `Options.ini` 的 `modsdisabled`；重勾并重启，**不要先存档** |
| CAS 特征格子错乱 / 滑杆失效 | 多个 UI / CAS 扩展抢同一资源（CASPart / SimHotspotControl） | `scan-conflicts` 按 `resourceTypes` 找同资源覆盖，按 L1 协商 |
| 房屋放不进去 / 空地段 | 缺配套 CC 或资料片 | S4TI 查该房屋 CC 引用，`check-health --tray` 看 `possibly_missing` |
| 重复色票 / CAS 里同一件衣服两份 | 同一 CC 在多个目录有副本 | `scan-duplicates`；完全相同副本经授权移入回收站 |
| 缓存/缩略图异常 | `localthumbcache.package` 过期 | 备份后清理对应缓存文件，重启 |

## 置信度判读

- BE `Possible Cause` 置信度 30% 左右：只能当优先检查线索，不能直接定性。
- BE `Broken Mods` 明确列出 / 高置信度（≥70%）：L0 候选，仍需跟用户确认处置方式。
- Sieve 的 `certainty=possible`：不得下断言，说明依据与把握。
