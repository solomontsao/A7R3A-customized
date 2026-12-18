# A7R3A dual_hud 移植进展

## 已完成

- 只读拉取 A7R3A `/usr/share/app/viewStlrec.uxc`（30,560 B）；
- 生成 `src/a7r3_dual_hud_payload.local.h`（2380 B）；
- A7R3A 偏移映射：
  - RecordPtr::getResID GOT/real: 0x121A6D8 / 0x798DB1
  - ~RecordPtr GOT/real: 0x121A634 / 0x798DA3
  - UserGetLayoutMode GOT/real: 0x8CD24C / 0x29C531
  - level route slot/real: 0x86041C / 0x17A121
  - parser call ret: 0x59FF4A
  - gate1 call ret: 0x1AE7FC
- `demo_a7r3a_dual.so` 注入：
  - HAS_PAYLOAD=1
  - HOOKS=1
  - INSTALL_RC=0
  - HUD=1 / EN=1

## 实测

切到电子水平仪模式，**未同时出现水平仪+直方图**。

统计日志：

```
SDK_DUAL_PARSE=0x2
SDK_DUAL_GATE1=0x4
SDK_DUAL_ROUTE=0x0
```

说明：

- getResID 载荷重定向 hook 生效；
- UserGetLayoutMode gate1 hook 生效；
- 但 level route hook **从未被调用**，因此未插入 histogram master。

## 下一步

1. 检查 A7R3A level 模式路由函数是否被原生代码调用（可能通过不同虚表/静态绑定）；
2. 或 A7R3A 的 layout 解析路径在 gate1 后未请求 histogram widget；
3. 需在 route hook 之外增加对 A7R3A 路由点的跟踪。

## route 调用诊断

已给 `dual_level_route_hook` 增加总调用计数与 `SDK_DUAL_ROUTE_ID` 日志，
用于确认 A7R3A level 模式是否调用该 route 函数、以及传入的 widget_id。

构建 `demo_a7r3a_dual3.so`（169,740 B）。
部署时 bridge 再次出现 `/tmp_bt` 串线/PID 读取失败，未完成注入。
相机已恢复 Mass Storage；VM 保持运行。

## route 确实被调用，但 widget ID 不同

dual3 日志：

```
SDK_DUAL_GATE1=0x2
SDK_DUAL_ROUTE=0x0
SDK_DUAL_ROUTE_ID=0x3a4f09ad
SDK_DUAL_ROUTE_ID=0x69709380
SDK_DUAL_ROUTE_ID=0x17aa1727
SDK_DUAL_ROUTE_ID=0xe1d297ad
SDK_DUAL_ROUTE_ID=0xcb5ae309
SDK_DUAL_ROUTE_ID=0xba45b714
SDK_DUAL_ROUTE_ID=0x9a3db812
SDK_DUAL_ROUTE_ID=0x4685248
```

说明：

- level route hook **确实被原生调用**；
- 但传入的 widget_id 与 R3 的 `WID_HISTOGRAM=0xc96d8ddc` / `WID_NEW_MASTER=0xd1153927` 不同；
- 因此 `g_route_hits` 始终 0。

下一步：把日志上限扩大到 64，采集完整 widget ID 列表，找出 A7R3A 的 histogram / new master ID。
dual4 构建后部署再次遇到 terminal 串线，未完成注入。
相机已恢复 Mass Storage；VM 保持运行。

## 完整 route ID 列表（A7R3A level 模式）

dual5 接管旧 hook 后安装成功，采集到 A7R3A route 实际 widget ID：

```
0x3a4f09ad 0x69709380 0x17aa1727 0xe1d297ad
0xcb5ae309 0xba45b714 0x9a3db812 0x04685248
0x9bad85d6 0x8005eda5 0x35a7d961 0xeded9606
0x2190a2ca 0x52c6c3bd 0x12b278f4
0xb2c79251 0xe740fe2e 0xe9d04ce2 0x9eecc42f
0xb2929c7  0x96bb3efe 0xdfe27ff2
0xb28e78c3
```

这些 ID 与 R3 的：

```
WID_HISTOGRAM   0xc96d8ddc
WID_ROOT_MASTER 0x984516c0
WID_NEW_MASTER  0xd1153927
```

完全不同，说明 A7R3A 在运行时对布局 widget ID 做了重新编码/映射。

## 结论

dual_hud hook 安装与 route 调用均正常，剩余工作是 **A7R3A widget ID 映射**：
- 需要找出 histogram source master 与 payload 注入用的 new master 在 A7R3A 的 ID；
- 不能直接把 R3 的 ID 常量搬过来。

相机仍在 service mode，dual5 模块在线；VM 保持运行。

## 按模式采集 route ID

MODE 标记来自 `UserGetLayoutMode` 返回值：

```
MODE=4 (电子水平仪)
  ROUTE_ID=0x8ddca918

MODE=6 (直方图)
  ROUTE_ID=0xd9d2f364
  ROUTE_ID=0x292c9e14
  ROUTE_ID=0x12b278f4
```

MODE=4 下还出现大量其他 route ID（布局控件路由）。

初步：

- level 专属：`0x8ddca918`
- histogram 相关：`0xd9d2f364 / 0x292c9e14 / 0x12b278f4`

但 A7R3A 运行时 ID 与 R3 的 WID 常量完全不同；且 payload 注入的新 master ID 也需 A7R3A 对应值，
目前尚不能直接替换 `WID_HISTOGRAM/WID_NEW_MASTER/WID_ROOT_MASTER`。

相机仍在 service mode，dual6 模块在线；VM 保持运行。

## route 函数的 ID 常量表

反汇编 A7R3A `0x17A120` level route 函数，其 literal pool 与 R3 基本一致，
包含大量运行时常量，例如：

```
0x2190A2CA 0xB2929C7 0x4685248 0x12B278F4
0x17AA1727 0x35A7D961 0x3A4F09AD 0x8DDCA918
0x69709380 0x9A3DB812 0xD1053927 0x9BAD85D6 ...
```

说明这些 route ID 是固件内固定 ID 表，不是运行时随机哈希；
R3 与 A7R3A 的差异来自 **table 项/版本不同**。

但 R3 dual_hud 使用的：

```
0xC96D8DDC / 0x984516C0 / 0xD1153927
```

并不直接出现在该 literal 表中，仍需继续定位对应 table 项/分支。

## 强制 histogram 映射实验

已构建 `demo_a7r3a_dual7.so`：

- 当 `/tmp_bt/dual_force_hist` 存在时；
- 对以下候选 route ID：
  ```
  0xD9D2F364 / 0x292C9E14 / 0x12B278F4 / 0x8DDCA918
  ```
  返回 `WID_NEW_MASTER=0xD1153927`。

用于验证哪个 ID 对应 histogram master。

部署时相机 service 会话复位，未完成注入。
相机已恢复 Mass Storage；VM 保持运行。

## histogram ID 命中：0xD9D2F364

分候选实验：

- `/tmp_bt/dual_hist_a` 映射 `0xD9D2F364`；
- `dual8` 注入后切电子水平仪模式：
  - **直方图出现，与水平仪同显**。

因此 A7R3A：

```
WID_HISTOGRAM = 0xD9D2F364
```

已更新 `a7r3_dual_hud.c`，并构建 `demo_a7r3a_dual_final.so`（170,004 B）。

最终 clean 版部署时 terminal 再次串线，未完成自然路径验证；
但候选 A 的强制映射已证明 ID 正确。
相机已恢复 Mass Storage；VM 保持运行。
