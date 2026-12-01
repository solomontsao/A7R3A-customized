# A7R3A native tab7 运行时验证

日期：2026-11-26 22:4x
目标：ILCE-7RM3A 1.00，im.elf PID 155，service mode，纯 RAM 注入。

## 1. 视觉确认（用户）

- 相机 MENU 标签栏出现第 **7** 个标签「**拓展菜单**」；
- 进入后上下翻页、切换 EV Shield / Dual HUD / 音效等选项均正常；
- 无卡死、崩溃、花屏。

## 2. 运行时统计（/tmp_bt/addon.log 片段）

```
SDK_TAB7_MLT_HITS=0x3b
SDK_TAB7_MGR_HITS=0x17
SDK_TAB7_TXT_HITS=0xd7
SDK_TAB7_SET=0x7f0a0000   # menu touch enable
SDK_TAB7_SET=0x7f040000   # sfx enable
SDK_TAB7_SET=0x7f040001   # sfx volume
SDK_TAB7_SET=0x7f0a0001   # menu touch disable
SDK_MTOUCH_EN=0x1 / 0x0
```

说明：
- `MLT_HITS` 59 次：PAS_MenuListTab 布局更新 hook 正常触发；
- `MGR_HITS` 23 次：CmnViewProcessDataMgr 的 get/set/exec 钩子正常；
- `TXT_HITS` 215 次：libObj TextSprite 文本 hook 正常；
- 设置项切换有 `SDK_TAB7_SET` 记录，菜单触摸使能也切换成功。

## 3. 结束/回滚

- 尝试写 `/tmp_bt/addon_quit` 时 bridge 返回 `GenericUsbException`；
- 随后相机复位并重新枚举为 Mass Storage `054C:0D99`，说明 service session 结束、进程重启；
- 所有 tab7 钩子都在 im.elf RAM 中，重启后自然恢复，无持久影响；
- 未写 `/usr`/Flash；`/tmp_bt` tmpfs 随重启清空。

## 4. 结论

A7R3A native tab7 **功能复现成功**：

- 第 7 个「拓展菜单」标签出现；
- 切页/选项操作正常；
- MLT/MGR/TXT 三类 hook 均有运行统计；
- 结束时通过相机复位回滚，未留持久修改。

后续可再跑一次带 `addon_quit` 的干净退出流程（本次收尾前相机已自行复位），并扩展其他模块。
