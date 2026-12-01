# 全局触控修复

## 问题

1. MD3 菜单没有「全局触控」开关；
2. 触摸只在 MD3 菜单内生效，其他原生菜单无效。

原因：

- 合并 demo 只安装了 input，没有安装 `a7r3_menu_touch`；
- MD3 触摸只走自己的事件轮询；
- 没有把 menu_touch 的启停与 MD3 开关联动。

## 修复

- 在 `demo_cert_entry.c` 中安装 `a7r3_menu_touch`；
- MD3 关闭时按全局开关启用并 tick menu_touch；
- MD3 打开时禁用 menu_touch，避免双动作；
- 新增 MD3 第 2 页「全局触控」开关：
  - 标题「全局触控」；
  - 副标题「原生菜单触摸控制」；
  - 触摸/按键可切换；
- 关闭 MD3 后按开关设置 input swallow(0, 1) 并启用 menu_touch；
- 重新生成 `md3_demo_labels.h`（46 labels）。

## 构建

`build/demo_a7r3a_all_final4.so`（441,368 B，含 menu_touch + 全局开关）。

## 待验证

- 相机需重启清空旧 hook，再注入 final4；
- 验证第 2 页开关；
- 关闭 MD3 后在原生菜单触摸导航。

## 轮盘后触控短暂失效修复

原因：

- ViewSettingMenu 的 VSM event hook 在方向键/轮盘操作后可能重建视图；
- `hook_vsm_d1/d0` 会清空 `g_cur_setting_view`；
- 下一次 tap 到来时 setting_view_valid 为 false，也没有 tab7 的 MLT notify 恢复，导致触摸失效；
- 再按一次方向键触发 MLT hook 才恢复。

修复：

- 在 `a7r3_menu_touch.c` 增加 `recover_vsm_from_mlt()`：
  - 在每次 `process_one_tap` 开头调用；
  - 从 `g_cur_mlt` 对象内扫描 vptr 等于 ViewSettingMenu vtable 的子对象；
  - 恢复 `g_cur_setting_view`；
- 同时在 MLT nav/cat hook 中调用 `set_mlt_ref()`，保证 g_cur_mlt 最新。

构建：`build/demo_a7r3a_all_final8.so`（444,592 B）

待相机重新连接后验证：用轮盘/方向键操作后立即触摸，应不再需要再按键激活。

## 最终验证成功

`demo_a7r3a_all_final8.so` 注入后，用户实测：

- 用相机轮盘/方向键操作多次；
- 紧接着触摸原生菜单，**立即生效**；
- 来回操作多次，不再出现短暂失效。

全局触控修复完成：
- MD3 第2页有「全局触控」开关；
- 关闭 MD3 后原生菜单触摸可用；
- 方向键/轮盘后触摸不再需要额外按键激活。
