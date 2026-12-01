# A7R3A 原生单列第 7 页主菜单

按上游 `feat/native-tab7-a1` 样式，新增合并 demo：

`demo_a7r3a_native_all.so`（328,668 B）

包含：

- input + menu_touch；
- 原生第 7 大类（单列主菜单，2 页 6+4 项）；
- dual_hud；
- pb_focus（`A7R3A_PB_NO_DISPTYPE`）；
- shutter_sfx。

第 7 页项目（由 a7r3_native_tab7 提供）：

1. EV 屏蔽
2. 水平仪+直方图
3. 回放对焦框
4. 菜单触摸
5. 快门音效
6. 音量
7. 音效选择
8. 试听
9. 刷新 SD
10. 恢复默认

与 MD3 自绘版不同，此版本直接使用索尼原生单列菜单渲染与按键/触摸交互。

部署时相机 service 会话复位，未完成注入；相机已恢复 Mass Storage。

## 注入结果

原生第7页版本注入日志：

```
SDK_TAB7_TEXT_HOOK=0x1
SDK_TAB7_MGR_HOOK=0x1
SDK_TAB7_MLT_HOOK=0x1
SDK_TAB7_INSTALLED=0x1
SDK_MTOUCH_HOOKS=0x1
SDK_DUAL_HOOKS=0x1
SDK_PB_HOOKS=0x1
SDK_SFX_INSTALL_OK
```

但用户实测打开 MENU 后菜单卡住/异常。
推测：native_tab7 的 MLT/布局 hook 与 dual_hud/pb_focus 的 view2 布局 hook 冲突。
相机已复位回 Mass Storage，VM 保持运行。
