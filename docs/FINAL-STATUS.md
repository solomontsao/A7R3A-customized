# A7R3A 移植最终状态

## 功能

| 功能 | 状态 |
|---|---|
| 原生第 7 大类拓展菜单 | 完成 |
| 原生菜单触摸控制 | 完成 |
| EV 曝光补偿拨盘屏蔽 | 完成 |
| 相册对焦点显示（pb_focus） | 完成，普通显示/放大隐藏/缩小恢复 |
| 认证标识入口（entry_cert） | 完成，设置5→设置7 显示「拓展菜单」 |
| MD3 自绘拓展菜单 | 完成，触摸/分页/主题/退出正常 |
| 水平仪+直方图同显（dual_hud） | 完成 |
| 电子快门自定义音效（shutter_sfx） | 安装成功，声音未接通（Uc 音频图） |

## 关键 A7R3A 偏移

### pb_focus
```
MPR_FEACORE_PTR_OFF     0x8656B4
MPR_FEACORE_VPTR_OFF    0x9F93D0
MPR_FEACORE_SENDCB_REAL 0x4FD1DD
LIBOBJ_PLAY_SINGLE_GOT  0x121B930
MPR_PLAY_SINGLE_REAL    0x8723F1
ViewSinglePb slots 0x861AD8/0x861ADC/0x861B88/0x861B8C/0x861B9C
ViewSinglePb reals 0x1EADA9/0x1EADF1/0x1F5AEB/0x1F5B75/0x1F7A2D
VU2 globals +0x150
```

### entry_cert
```
ProcMgr guard/inst 0xA48C5C/0xA48C60
Cert getter 0x3EC8D9
Cert guard/inst 0xA6F4D0/0xA6F4D4
Cert vptr 0x88D998
setString GOT 0x121ABB4
setString(uint) 0x5DBE89
setString(cstr) 0x5DC021
```

### dual_hud
```
WID_HISTOGRAM   0xD9D2F364
WID_NEW_MASTER  0xD1153927
RecordPtr getResID GOT/real 0x121A6D8/0x798DB1
~RecordPtr GOT/real 0x121A634/0x798DA3
UserGetLayoutMode GOT/real 0x8CD24C/0x29C531
route slot/real 0x86041C/0x17A121
```

### EV/input
```
osal_rcv GOT 0x121C9D8
GetPhyKeyStatus GOT 0x121CAA8 / real 0x84B7F9
GetEventStatus GOT 0x121AD44 / real 0x84C85D
```

## 构建产物

- `build/demo_a7r3a_all_final.so`（401,212 B）完整合并版；
- `build/demo_a7r3a_dual_final.so`（170,004 B）dual_hud；
- `build/demo_a7r3a_md3.so` MD3；
- 其他探针。

## 当前限制

- shutter_sfx 无声音：ADF 调用成功，但未接入 Uc 音频图；
- combined 合并版最后一次部署被 bridge 串线打断，需干净 service 会话复测。

## 合并回归进展

- 完整合并 `demo_a7r3a_all_final.so` 安装成功，但进入菜单/拍摄界面后相机卡住，无法退出；
- 改为增量回归：
  - `demo_a7r3a_md3_min.so`（entry_cert + MD3 + input，无 dual/pb/sfx）：
    **service mode 下能正常进入菜单并打开 MD3**；
  - `demo_a7r3a_md3_dual.so`（再加 dual_hud）已构建，但部署时 terminal 串线，未完成测试。
- 下一步：逐个加入 dual / pb / sfx，定位合并冲突模块。

相机已恢复 Mass Storage；VM 保持运行。

## 合并冲突定位

- MD3 + dual：两项都正常；
- MD3 + pb_focus：菜单卡住/异常；
- 结论：**pb_focus 与 MD3 组合冲突**。
- 已构建 `demo_a7r3a_md3_pb2.so`（entry_cert 先安装，再安装 pb），待相机重启后测试。

相机已恢复 Mass Storage；VM 保持运行。

## pb + dual 冲突结论

增量组合结果：

| 组合 | 结果 |
|---|---|
| MD3 最小 | 正常 |
| MD3 + dual | 正常，双显可用 |
| MD3 + pb（entry 先装） | 正常，菜单 + 对焦框 |
| MD3 + dual + pb（无 sfx） | 切电子水平仪时闪退/复位 |
| pb 先于 dual 安装 | 仍闪退 |

结论：**pb_focus 与 dual_hud 存在内在冲突**，与安装顺序无关；
在切换电子水平仪/布局模式时触发相机复位。

## 可用稳定组合

- `demo_a7r3a_md3_dual.so`：MD3 + dual（无 pb）；
- `demo_a7r3a_md3_pb2.so`：MD3 + pb（无 dual）；
- 全功能合并暂不可用。

相机已恢复 Mass Storage；VM 保持运行。

## pb+dual 冲突持久日志

为定位冲突，构建 `demo_a7r3a_combprobe.so`（仅 input + pb + dual，日志写 `/setting/comb_log.txt`）。

切换电子水平仪后相机复位，恢复后读取日志：

```
SDK_COMB_ALIVE
SDK_COMB_INPUT=0x0
SDK_COMB_PB=0x0
SDK_COMB_DUAL=0x0
SDK_PB_STAT=0x30410
SDK_PB_STAT=0x30412
SDK_DUAL_MODE=0x4
SDK_DUAL_MODE=0x0
SDK_DUAL_MODE=0x4
```

说明：

- pb/dual 安装均成功；
- 崩溃发生在 `UserGetLayoutMode` 返回 MODE=4 后、level route hook 之前；
- 即 dual 的 level 布局应用阶段与 pb 已安装的 FeaCore/GetDispType/View2 hooks 冲突。

稳定组合仍为：
- MD3 + dual（无 pb）；
- MD3 + pb（无 dual）。
相机已恢复 Mass Storage；VM 保持运行。

## 动态切换尝试

尝试两种方案：

1. worker 异步切换（UserGetLayoutMode 通知 → worker remove pb/install dual）；
2. 在 layout hook 内同步切换（remove pb/install dual directly）。

结果：切电子水平仪仍然闪退/相机复位。

说明冲突不是简单安装顺序/时机能规避；pb 的 FeaCore/GetDispType/View2 hook
与 dual 的 layout/route hook 存在更深层冲突（可能共享布局对象/回调状态）。

最终建议：pb 与 dual 二选一，做成两个稳定构建：
- `demo_a7r3a_md3_dual.so`：MD3 + dual；
- `demo_a7r3a_md3_pb2.so`：MD3 + pb。

相机已恢复 Mass Storage；VM 保持运行。

## pb + dual 冲突根因：GetDispType hook

通过逐项禁用 pb hook 测试：

- 禁用 `pb_get_disp_type_hook`（`-DA7R3A_PB_NO_DISPTYPE`）；
- 保留 pb 其余 FeaCore / PlaySingle / ViewSinglePb hooks；
- 再与 dual 同时启用。

结果：

- 切电子水平仪模式**不再闪退**；
- 水平仪 + 直方图正常同显。

结论：冲突来自 pb 的 **GetDispType GOT hook** 与 dual 的 layout/route 交互；
禁用该 hook 后双模块可共存。

已构建完整合并版：

- `build/demo_a7r3a_all_final3.so`（400,864 B）
- 编译宏：`-DA7R3A_PB_NO_DISPTYPE`

待相机重启后完成最终全功能回归。

相机已恢复 Mass Storage；VM 保持运行。

## 全功能合并成功（最终）

`demo_a7r3a_all_final3.so`（400,864 B，`-DA7R3A_PB_NO_DISPTYPE`）注入后：

用户实测四项全部正常：

1. 设置5 → 设置7 →「拓展菜单」正常打开 MD3；
2. 电子水平仪 + 直方图同显，切模式不闪退；
3. 回放照片正常显示对焦框；
4. 转动 EV 补偿拨盘，曝光值保持不变。

全功能合并完成。

## 最终构建

- `build/demo_a7r3a_all_final3.so`
- 关键冲突修复：pb_focus 的 GetDispType hook 与 dual_hud 冲突，
  编译时使用 `A7R3A_PB_NO_DISPTYPE` 关闭该 hook。

## 唯一剩余

- shutter_sfx 安装成功，但 ADF 声音仍未接通（缺 Uc 音频图注册）。
