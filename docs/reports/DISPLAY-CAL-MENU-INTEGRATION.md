# A7R3A 拓展菜单接入屏幕校色（实现记录）

日期：2026-12-18  
菜单来源：https://github.com/1219864497a-tech/A7R3A-expanded-menu V1.80（不是本地 MD3）

## 1. 已实现的菜单

MENU → 第 7 类 → 第 3 页 → **屏幕校色**（二级菜单，2 页）：

- 第 1 页：启用屏幕校色 / 配方预设 / 色温 / 色调
- 第 2 页：饱和度 / 对比度 / 伽马 / 恢复默认配方

配方预设（ZV-E10 同名参数映射）：
`自定义 / D65 标准 / 苹果 P3 / 清晰冷白 / 户外高对比 / 低饱和`

参数范围 -30..+30，共 61 档（步进 1）。
修改参数后预设自动变为「自定义」。

## 2. 后端模块

`local/modules/a7r3_display_cal.c`：

- 打开 `/dev/mem` 映射 `0xF3445000` VPH 页。
- 目标 CCM A + 3×33 1D LUT。
- 使用 VPH 指纹检测显示路径：
  - 0x100: LCD 0x8010 / EVF 0xA010
  - 0x05C: LCD 0x2FF02FF / EVF 0x3BF03BF
- 启用后每次 tick：
  - 若当前页是 stock，或显示路径切换，自动重施当前配方；
  - 切到 EVF 时读取 EVF stock LUT 作为计算基线；
  - 切回 LCD 时按 LCD stock LUT 重新计算并重施。
- 参数改变时（`g_need_apply`）立即覆盖旧目标；不依赖 stock 状态。
- 不设自动关闭；关闭 = 菜单开关或恢复默认；不写 Flash/Backup。
- 使用独立 pthread worker（45ms），不依赖主循环 tick 是否被调用。
- 全部 double 运算使用 **soft-float + compiler_rt**；不能用 softfp/VFP（相机进程会收到 SIGILL）。
- `a7r3_display_cal_install/remove`、`get/set_enabled`、`get/set_preset`、`get/set_param`、`reset`、`tick` 均为真实实现；原 compat stub 已废弃。

## 3. 菜单接入

`local/modules/a7r3_native_tab7.c`：

- 新增 PROC_ID 0x7f2f..0x7f37，扩展 PROC_ID_EXT_MAX。
- 新增合成字符串 0x7f010200..0x7f01027c；text hook 范围扩到 0x7f0102ff。
- 第 3 页增加第 5 行「屏幕校色」style-3 二级菜单。
- 二级菜单 2 页，共 8 行；选项表：
  - 6 个预设
  - 5 个参数 × 61 档
- getter/setter/exec 均接入 display_cal API；重置全默认也调用 display_cal_reset。
- 菜单项在 display_cal 未就绪时置灰。

`local/a7r3a_entry.c`：
- include/install/tick/remove display_cal。
- 实测即使主循环 tick 未调用，显示校色 worker 也独立运行。

## 4. 构建中的关键排错

1. 首版用 `double` + `softfp`（VFP 指令）：切换校色时 `SDK_FAULT=4`（SIGILL），地址在 addon 内，无 APPLY；结论：A7R3A 的 im.elf 进程不接受 VFP 指令，必须用软件浮点。
2. 改回 `-mfloat-abi=soft` 后出现 `__aeabi_*` 未定义；用 Zig 编译 `compiler_rt.zig`（`-fPIC -O ReleaseFast`）生成 `libcompiler_rt_pic.a` 链接，强未定义 0。
3. 二次注入若旧模块未清干净，会出现 `SDK_IOCTL_RC` 非 1、`SDK_PB_VPTR_MISMATCH`、`SDK_MTOUCH_HOOK_MISMATCH`、`SDK_TAB7_BAD_ROOT`；需相机关机/拔电池清 RAM 后重新注入。正常 clean boot 日志：`SDK_PF_BAD=0`, `SDK_IOCTL_RC=1`, `SDK_TAB7_INSTALLED=1`。
4. 首次（无 worker）时菜单能改参数但无颜色变化：日志有 `SDK_DCAL_ON`、无 APPLY；说明主循环的 tick 调用未生效/被优化掉。加独立 worker 后正常。
5. 菜单中与 `g_dcal_preset_props` 的命名冲突已修复（选项表改名 `g_dcal_preset_opt_*`）。

## 5. 实测

- 新菜单可见，可进入。
- 启用 → LCD 有可见颜色变化：
  - `SDK_DCAL_ON` → `SDK_DCAL_APPLY_MODE=0` → `SDK_DCAL_APPLY` → `SDK_DCAL_EQ_TARGET=1`。
- 预设切换 / 色温、色调、饱和度、对比度、伽马调整 → 每个都有 `SET_PRESET/SET_PARAM` + `APPLY`，用户确认颜色变化。
- LCD → EVF → LCD：日志出现两次 `MODE_CHANGE`，分别 `APPLY_MODE=1` / `APPLY_MODE=0`，`EQ_TARGET=1`；用户确认改变。
- 关闭／恢复默认：`SDK_DCAL_OFF` → `SDK_DCAL_ON=0`；画面恢复正常。
- 测试全程 0 fault（软件浮点版）。
- 当前相机状态：软件浮点版菜单已加载，屏幕校色已关闭（stock）；菜单在 RAM，断电清除。

## 6. 构建/交付文件

- `a7r3a-expanded-menu-work/dist/A7R3A-expanded-menu-display-cal.so`：本次构建（1.7 MB，软件浮点 + compiler_rt）。
- `a7r3a-expanded-menu-work/dist/A7R3A-expanded-menu-display-cal.patch`：对 V1.80 源码的 patch。
- `a7r3a-expanded-menu-work/dist/A7R3A-expanded-menu-display-cal-src.zip`：修改后的 local/ 和 build.ps1 源码。
- `a7r3a-expanded-menu-work/dist/libcompiler_rt_pic.a`、`SHA256SUMS.txt`、`README.md`。
- 日志：`a7r3/work/r3a-inject/addon-dcal-test.log`。

## 7. 已知限制/未完成

- 本次测试为了隔离校色，临时存在 `/tmp_bt/addon_nolut`、`addon_nogesture`、`addon_nosfx`；因此本次运行没有安装 LUT/gesture/SFX。构建的 `.so` 包含 gesture/LUT 源码，正常无 gate 时按菜单行为安装；但未在本次测试中验证完整组合。
- SFX 菜单和画幅遮罩需要 P5 的额外偏移；本次构建没有编入这两个模块，保留 weak stub；原仓库的这两个模块在本构建中不完整。
- 屏幕校色参数写的是 VPH，断开/关闭/重启即消失；无持久化。
- 本构建的源码基于的本地 A7R3A offset 补丁非 P5 完整树；`build.ps1` 若没有 P5 目录仍会含 TODO 偏移（这是上游仓库本身的问题）。本次 `.so` 是用已验证的 local 模块 + 本机 A7R3A offsets 编译的。
