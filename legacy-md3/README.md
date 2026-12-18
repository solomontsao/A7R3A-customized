# A7R3A-customized

Sony **ILCE-7RM3A（A7R3A）** 纯 RAM 拓展菜单移植研究与实践。

本项目基于 [Kevin2651486613/a7r3-ram-extension-menu](https://github.com/Kevin2651486613/a7r3-ram-extension-menu) 的
`feat/native-tab7-a1` 思路，将 A7R3（ILCE-7RM3 v3.10）的原生第 7 大类/拓展菜单相关功能移植到
**A7R3A 固件 1.00（37161_01.2021032401）**。

## 特性

| 功能 | 状态 |
|---|---|
| 原生第 7 大类拓展菜单 | ✅ |
| 原生菜单触摸 / 全局触控开关 | ✅ |
| MD3 自绘拓展菜单（小卡片） | ✅ |
| 认证标识入口（设置5 → 设置7 → 拓展菜单） | ✅ |
| EV 曝光补偿拨盘屏蔽 | ✅ |
| 电子水平仪 + 直方图同显 | ✅ |
| 回放照片对焦框显示（pb_focus） | ✅ |
| 自定义快门音效（静音/电子快门） | ✅ |

## 最终版本

- 构建：`build/demo_a7r3a_final_sfx.so`（456,684 B）
- 注入：`ptrace + remote mmap2 + mem_writer + dlopen`，纯 RAM，仅 `/tmp_bt` tmpfs
- 不写 Flash / 不修改 Backup / 不 patch .text

> 纯 RAM 模块仅在 **service mode** 有效；切正常模式重启后失效。

## 目录

```
docs/    移植研究、偏移、调试与最终报告
src/     A7R3A 移植后的 C 源码（a7r3_*、demo_a7r3a_*、demo_cert_entry、md3 labels）
tools/   host 侧 service 部署与 RPC bridge 脚本
build/   最终合并 .so
```

## 关键文档

- `docs/RELEASE-A7R3A.md` — 最终版本说明、关键偏移、限制
- `docs/SFX-PORT.md` — shutter_sfx / Uc 音频图逆向全过程
- `docs/MD3-PORT.md` — entry_cert / MD3 菜单移植
- `docs/GLOBAL-TOUCH.md` — 全局触控与 VSM/MLT 恢复
- `docs/DUAL-HUD-PORT.md` — 水平仪+直方图同显
- `docs/PB-FOCUS-PORT.md` — 回放对焦框
- `docs/EV-DIAL-PORT.md` — EV 拨盘屏蔽
- `docs/FINAL-STATUS.md` — 阶段性结论
- `docs/NATIVE-MENU.md` / `docs/TOUCH-MODULE.md` — 原生第7页与触摸模块

## 构建

源码需使用与 A7R3A 匹配的 ARM32 交叉工具链（本项目使用 Zig cc）：

```bash
cc --target=arm-linux-gnueabi -mcpu=cortex_a9 -mfloat-abi=soft \
  -shared -fPIC -O2 -nostdlib -ffreestanding -fno-builtin \
  -fno-exceptions -fno-unwind-tables -fno-asynchronous-unwind-tables \
  -fvisibility=hidden -Isrc ...
```

链接 A7R3A 固件库（需自行从设备提取，不入库）：
`libc-2.11.2.so / libdl-2.11.2.so / libpthread-2.11.2.so / libObj.so / viewUnified2.so / libBizFw.so / libInfraFsys.so`。

编译后需将 dynamic tag `DT_RELCOUNT` 改写为 `DT_DEBUG`（或等价处理），具体见仓库源码与部署脚本。

## 说明

- 本项目仅用于个人设备研究、备份与自定义，不提供任何 Sony 固件或提取库；
- 所有偏移/常量均针对 **A7R3A fw 1.00**，其他固件版本不保证兼容；
- 注入有风险，操作前请自行评估并做好设备备份。

## 状态

最终六项功能已实机回归通过，详见 `docs/RELEASE-A7R3A.md`。
