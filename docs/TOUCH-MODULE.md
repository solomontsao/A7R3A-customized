# A7R3A menu-touch / input 模块扩展

日期：2026-11-26 22:5x
目标：ILCE-7RM3A 1.00，im.elf PID 155，service mode，纯 RAM。

## 1. 偏移移植

### menu-touch（commit `be191fd`）

- ViewSetting vptr/slots：`0x008639D0`，D1/D0/EV slots `0x8639F0/0x8639F4/0x863ABC`，real `0x15AF01/0x15AF07/0x216055`
- PAS/MLT：vptr `0x8BCB18`，nav/cat slots `0x8BCCC8/0x8BCCCC`，real `0x56E7CB/0x56E783`
- CAT：vptr `0x8BF1D0`，upd/nav `0x8BF37C/0x8BF380`，real `0x57DDF9/0x57D6FD`
- GRP：vptr `0x8B4328`，upd/nav `0x8B44D4/0x8B44D8`，real `0x53884D/0x538625`
- BELT vptr `0x8B3C18`；popup get count `0x53BFC5`
- caution word `0x00A6CE7C`（R3 `0xA6CD2C` +0x150）

### input（commit `c7a90fe`）

- osal GOT：`0x121C9D8 / 0x121C8C0 / 0x121C474 / 0x121CBB0`
- GetPhy/GetEv GOT：`0x121CAA8 / 0x121AD44`，real `0x84B7F9 / 0x84C85D`
- s_InfraTp / s_InfraInput：`0x12D4FD4 / 0x12D5000`

## 2. 构建

`build/demo_a7r3a_touch.so`（tab7 + input + menu-touch）：
- 311,312 B，SHA-256 `cec74ca43d68a460b351e9943736d8926a73a11b58ea40cebdf83b00d49a0a79`
- 已移除 `DT_RELCOUNT`（将 tag 改为 `DT_DEBUG`，避免 glibc 2.11.2 BIND_NOW 问题）
- 无 NEON

## 3. 注入结果

```
SDK_A7R3A_TOUCH_ALIVE
SDK_EV_HOOKS=0x1
SDK_OSAL_HOOK=0x6fe69d8
SDK_OSAL_ORIG=0x4053ed9
SDK_MTOUCH_HOOKS=0x1
SDK_TAB7_...INSTALLED=0x1
```

触摸事件确实进入 hook：

```
SDK_MTOUCH_TAP=0x10700fb
SDK_MTOUCH_RES=0x0
SDK_MTOUCH_TAPS=0x36
SDK_MTOUCH_ACTS=0x0
...
SDK_MTOUCH_TAPS=0x38
SDK_MTOUCH_ACTS=0x0
```

## 4. 结论

- menu-touch/input 的 hook **安装成功**，触摸事件被捕获（taps=0x38）；
- 但 `SDK_MTOUCH_ACTS` 始终为 0，用户主观感受“触摸无反应”；
- 说明触摸坐标/动作映射（A7R3A popup 几何或坐标校准）尚未对齐，不是 hook 失败；
- 无崩溃，quit 后 `SDK_MTOUCH_RESTORED=0x1`、`SDK_OSAL_RESTORED`、tab7 还原正常。

## 5. 下一步

1. 对比 `SDK_MTOUCH_TAP` 坐标与 A7R3A 实际 tab/选项位置，修正 `process_one_tap` 的校准/区域判断；
2. 或先以方向键方式验证 menu-touch 的 action 映射；
3. 再考虑音效/对焦模块（shutter_sfx 需要 libBizFw A7R3A 偏移，pb_focus 需要 libmpr 重定位）。

相机已恢复 Mass Storage；本轮无 Flash 写入。

## 6. 进一步诊断（本轮）

`SDK_MTOUCH_TAP=0x10700fb` 解包为 `x=0x107(263), y=0xfb(251)`；
`SDK_MTOUCH_RES=0x0` 表示 `setting_view_valid()` 返回 false（或不在已知 menu 状态），
因此 `process_one_tap` 没有进入 `handle_main_menu_tap`。

即：

- 触摸事件捕获链 ✅（taps 递增）；
- ViewSettingMenu 生命周期跟踪 ❌（`g_cur_setting_view` 未建立/已清空）；
- 所以坐标/动作映射尚未执行。

下一步需要在 `a7r3_menu_touch.c` 的 `hook_vsm_ev`/`process_one_tap` 加临时计数日志，
确认 A7R3A 的 ViewSettingMenu `+0xEC` 槽是否就是 onEvent、以及 `+0x04/+0x130` 布局是否变化。

## 7. 调试日志结果（强制 enable）

注入 `demo_a7r3a_touch_dbg2/3` 后：

```
SDK_VSM_EV_HIT=0x1
SDK_VSM_EV_SELF=0x26984fd8
SDK_VSM_EV_ST=0xfffffff6
SDK_VSM_EV_LV=0x1
...
SDK_MTOUCH_VIEW=0x26984fd8
SDK_MTOUCH_VALID=0x0
SDK_MTOUCH_TAP=0x...
SDK_MTOUCH_RES=0x0
```

- ViewSettingMenu 的 `+0xEC` 槽**确实会被调用**（EV_HIT 递增），
  但 `self+0x04` 读到 `0xfffffff6`（-10），`+0x130` 读到 1；
- `setting_view_valid()` 仍为 0，说明 `self` 可能不是对象主基址（多继承/次级 vtable 的 this 调整），
  或 A7R3A 的 state/level 字段布局已变化；
- 已确认不是触摸事件捕获问题，也不是 hook 未安装问题。

## 8. 下一步（精确）

1. 在 `hook_vsm_ev` 中记录 `*(u32*)self`、`*(u32*)(self-4)`、`*(u32*)(self+4)` 及
   `base+VU2_VIEW_SETTING_VPTR`，定位实际的 vtable/this 偏移；
2. 用正确的对象基址读取 state/level（或改用 MLT 状态驱动触摸区域判断）；
3. 再重测点击/滑动动作。

## 9. vptr 调试结果与修正

实测：

```
SDK_VSM_VT0=0x1586b9d8
SDK_VSM_EXP=0x1586b9d0
SDK_VSM_VT0 比 EXP 高 8 字节
```

说明 A7R3A `ViewSettingMenu` 对象实际 vptr 是 **`0x008639D8`**，
不是 repo 原先假设的 `0x008639D0`；因此：

- `setting_view_valid()` 的 vptr 比较失败；
- D1/D0 槽也差了 8 字节；
- EV 槽绝对地址恰好仍是 `0x00863ABC`，所以 hook 能被调用，但对象校验失败。

### 已修正（commit `d0b6b75`）

```
VU2_VIEW_SETTING_VPTR     0x008639D8
VU2_VIEW_SETTING_D1_SLOT  0x008639F8  (+0x20)
VU2_VIEW_SETTING_D0_SLOT  0x008639FC  (+0x24)
VU2_VIEW_SETTING_D1_REAL  0x00207585
VU2_VIEW_SETTING_D0_REAL  0x002075F1
VU2_VIEW_SETTING_EV_SLOT  0x00863ABC  (+0xE4)
VU2_VIEW_SETTING_EV_REAL  0x00216055
```

已构建 `build/demo_a7r3a_touch_dbg5.so`，但本轮 USB 重新 attach 失败，
未能完成修正后的注入重测；相机已恢复 Mass Storage。

## 10. 下一步

1. 重新切服务模式并注入 `demo_a7r3a_touch_dbg5.so`；
2. 读 `SDK_VSM_EV_ST/LV`，确认 `SDK_MTOUCH_VALID=1`；
3. 再测试点击/滑动是否产生 `SDK_MTOUCH_ACTS>0`。

## 11. 修正后重测（vptr=0x8639D8）

修正后 VSM 事件：

```
SDK_VSM_EV_HIT=0x1
SDK_VSM_EV_SELF=0x27932bf8
SDK_VSM_VT0=0x1586b9d8
SDK_VSM_EXP=0x1586b9d8     # 修正后一致 ✅
SDK_VSM_EV_ST=0xfffffff6
SDK_VSM_EV_LV=0x1
```

但触摸时：

```
SDK_MTOUCH_VIEW=0x0
SDK_MTOUCH_VALID=0x0
SDK_MTOUCH_TAPS=0x37
SDK_MTOUCH_ACTS=0x0
```

- vptr 修正已生效（EXP == VT0）；
- 但 tap 发生时 `g_cur_setting_view` 已被清空（0）；
- `+0x04` 仍读到 `-10`，state/level 布局或对象生命周期仍需处理。

结论：vptr 问题解决了，但 **ViewSetting 生命周期跟踪**仍会在菜单交互过程中被 D1/D0 或对象销毁清空。
下一步应改为：
1. 在 MLT update hook 中记录当前设置视图/状态；
2. 或在 `process_one_tap` 时从 MLT/root 重新推导 state/level，不依赖 `g_cur_setting_view`。

## 12. MLT 恢复 ViewSetting 指针（已实现，未重测）

commit `ce43445`：

在 `a7r3_menu_touch_notify_mlt()` 中扫描 MLT 对象前 0x400 字节的指针字段，
若某指针指向的对象 vptr == `base + 0x008639D8`，则用它恢复
`g_cur_setting_view`，并记录：

```
SDK_MTOUCH_VSM_FROM_MLT=<cand>
```

这样不依赖短暂的 VSM event 窗口。

已构建 `build/demo_a7r3a_touch_dbg6.so`（306 KB），但本轮 USB attach 再次失败，
未完成注入重测；相机已恢复 Mass Storage，VM 停止。

## 13. 下一步

重新切服务模式并注入 `demo_a7r3a_touch_dbg6.so`：

1. 检查日志是否出现 `SDK_MTOUCH_VSM_FROM_MLT`；
2. 检查 `SDK_MTOUCH_VIEW` 是否在 tap 时非 0；
3. 再确认 `SDK_MTOUCH_VALID=1` 和 `ACTS>0`。

## 14. MLT 恢复重测结果

注入 `demo_a7r3a_touch_dbg6.so` 后：

- `SDK_MTOUCH_HOOKS=1`、`SDK_MTOUCH_EN=1`、tab7 安装正常；
- 日志中**没有** `SDK_MTOUCH_VSM_FROM_MLT`；
- tap 时 `SDK_MTOUCH_VIEW=0x0`、`VALID=0`、`ACTS=0`；
- `TAPS=0x8c`，触摸事件仍能捕获；
- quit 后 `MTOUCH_RESTORED=1`、`OSAL_RESTORED`、tab7 还原正常。

结论：MLT 对象前 0x400 字节内没有直接指向 ViewSettingMenu 的指针（或偏移更远），
所以“从 MLT 恢复 view”在本轮没有命中。下一步需要：

1. 扩大 MLT 扫描范围/递归对象图；
2. 或改从 root/selected/category 推导 state/level；
3. 或不依赖 state，直接按 tap 区域发送方向键/Enter（键盘等价路径）。

## 15. 不依赖 ViewSetting 的区域触摸（已实现，未重测）

commit `6cb2c57`：

`process_one_tap` 在 `setting_view_valid()` 失败时增加区域回退：

- `y<65`：顶部 7 tab，按 tap x 计算目标 tab，通过 LEFT/RIGHT 切页；
- `65<=y<125`：左/右区域发 LEFT/RIGHT；
- `125<=y<=429`：发 ENTER（对应行）；
- 其他区域：发 ENTER；
- 记录 `SDK_MTOUCH_REGION_TAB` / `SDK_MTOUCH_REGION_ROW`。

这样即使 `g_cur_setting_view=0`，触摸也会产生键盘动作。
已构建 `build/demo_a7r3a_touch_dbg7.so`（308 KB），但本轮 USB attach 未成功，未注入重测。
相机已恢复 Mass Storage，VM 停止。

## 16. 区域触摸回退成功（本轮）

注入 `demo_a7r3a_touch_dbg7.so` 后实测：

```
SDK_MTOUCH_TAPS=0x17
SDK_MTOUCH_ACTS=0x16
SDK_MTOUCH_REGION_TAB=0x1
SDK_MTOUCH_REGION_TAB=0x7
...
```

用户确认：

- 点击顶部 tab 会切页；
- 点击列表行有 ENTER/选项反应；
- 无卡死/崩溃。

说明“区域坐标 + 键盘等价注入”方案成功绕开了 `g_cur_setting_view` 生命周期问题。
`ACTS` 与 `TAPS` 基本同步（少量 tap 在边界区域不动作）。

## 17. 当前运行状态（按要求保持）

- VM **保持运行/界面挂起**，未退出；
- 相机仍在 service mode，tab7 + input + menu-touch 模块在线；
- 没有写 Flash；
- 需要结束时可在相机服务终端创建 `/tmp_bt/addon_quit`，或直接重启相机。

## 18. 触摸与手指位置不一致：校准/原生双击分析（本轮）

### 校准样本（raw -> mapped）

多个 tap 的 `SDK_TP_CAL_RAW` / `SDK_TP_CAL_XY`：

```
raw(x=91,y=27)  -> mapped(228,50)
raw(x=236,y=29) -> mapped(591,54)
raw(x=214,y=238)-> mapped(536,447)
```

说明 `calibrate_touch()` 的原始->屏幕映射基本是线性放大的：

- x ≈ 2.5 × raw_x；
- y ≈ 1.88 × raw_y。

### 新发现

1. 之前 180° 翻转（x=639-x, y=479-y）是**错误猜测**，已移除；
2. 区域回退改为：
   - 顶部 tab：先发 `UP` 聚焦 tab 栏，再退到第 1 个、右移到目标；
   - 列表：先发 `DOWN` 聚焦列表，再回到顶部、下移到目标行；
3. 关键怀疑：**Sony 原生触摸处理没有被 swallow**，用户点按会同时触发原生选中和我们的合成按键，导致“反应不是手指下的控件”。
   - demo 已改为 `a7r3_input_set_swallow(0, 1)`（吞掉原生触摸，只保留我们的映射）。

### 本轮测试阻塞

- deploy 多次遇到 bridge 会话复位、maps 读取截断、`chmod`/`tmpfs` 误判；
- 新版本 `demo_a7r3a_touch_dbg12.so` 未完成有效注入测试；
- 相机已恢复 Mass Storage；VM 保持运行（未退出）。

### 下一步

1. 重新切服务模式，注入 `demo_a7r3a_touch_dbg12.so`；
2. 确认 `SDK_MTOUCH_ACTS` 增长且**只触发一次**（没有原生+合成双动作）；
3. 若仍偏移，用 `SDK_TP_CAL_RAW/XY` 的更多样本拟合仿射矩阵，替换 `calibrate_touch` 的字段读取。

## 19. 触摸命中修正成功（本轮）

关键修正：

1. **swallow 分支先采集 tap 再 free msg**（之前 free+continue 导致 tap 不采集）；
2. 顶部 tab 改用 **FN + `g_req_mlt_cat` 精确跳转**，不再用 LEFT/RIGHT 猜当前位置；
3. 列表行改用 **`g_req_mlt_row` + MLT nav override** 精确覆盖目标行，再 ENTER；
4. demo 保持 `a7r3_input_set_swallow(0, 1)`，避免原生触摸与合成按键双动作。

实测日志：

```
SDK_MTOUCH_REGION_TAB=0x6
SDK_MTOUCH_REGION_ROW=0x0/0x1
SDK_MTOUCH_TAPS=0x21
SDK_MTOUCH_ACTS=0x14
```

用户确认：**点击 tab/列表行现在命中手指位置，且只动作一次**。
部分边界 tap 不动作（`ACTS<TAPS`）属于正常过滤。

## 20. 当前状态

- VM 保持运行（未退出）；
- 相机仍处于 service mode，tab7 + input + menu-touch 在线；
- 未写 Flash；
- 需要结束时可在终端创建 `/tmp_bt/addon_quit` 或重启相机。
