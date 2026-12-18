# 技术来源与许可

本仓库是 A7R3A（ILCE-7RM3A fw 1.00）个人研究/自定义项目。整体按 **GPL-3.0** 发布。

## 上游与来源

| 来源 | 作用 | 版本 / 链接 | 许可 |
|---|---|---|---|
| `1219864497a-tech/A7R3A-expanded-menu` | 原生第 7 类拓展菜单 V1.80 框架、菜单触摸、SFX、画幅遮罩、LUT 等 | V1.80，commit `f026721` · <https://github.com/1219864497a-tech/A7R3A-expanded-menu> | GPL-3.0 |
| `Kevin2651486613/a7r3-ram-extension-menu` | 原生第 7 类 / MD3 / 早期 A7R3A 移植研究 | <https://github.com/Kevin2651486613/a7r3-ram-extension-menu> | GPL-3.0 |
| 本仓库旧 MD3 研究 | A7R3A 偏移、双显 WID、SFX、PB focus 等前期研究 | `legacy-md3/`（2026-12-01 快照） | 本仓库 GPL-3.0 |
| ZVE10-Plugin 校色研究 | 配方预设的参数→颜色矩阵/色调曲线公式（参考/派生） | 本地研究参考；详见 `docs/reports/DISPLAY-CAL-MENU-INTEGRATION.md` | GPL-3.0 |
| `ma1co/Sony-PMCA-RE` | VM-Bridge 的 Sony PMCA / USB 协议部分 | 随 VM-Bridge 的 `pmca/` 子目录 | MIT（原作） |
| libusb / pycryptodome | VM 侧 USB / 加密依赖 | 由 VM 系统包提供（python3-usb / python3-pycryptodome） | 各自开源许可 |
| LLVM compiler-rt | `libcompiler_rt_pic.a`（soft-float 数学） | 由 Zig 自带 compiler_rt 构建 | Apache-2.0 WITH LLVM-exception |

> 说明：上游部分文件/旧文档中的 “MIT” 字样是历史遗留；V1.80 上游仓库许可为 GPL-3.0，本仓库的组合 `.so` 按 GPL-3.0 分发。第三方组件各自的原始许可仍按其自身许可。

## 重要不包含项

- 不包含 Sony 固件 bin/镜像。
- 不包含从 Sony 固件提取的 `libc-2.11.2.so` / `libdl-2.11.2.so` / `libpthread-2.11.2.so` / `libObj.so` / `viewUnified2.so` 等；`expanded-menu/sysroot/` 仅有 README 与 compiler-rt 数学库说明。
- 不包含 `A7C ScreenCal`（PolyForm Noncommercial）的任何代码或二进制；仅作为研究参考，未集成。
- 不包含用户 SD 卡里的 LUT 素材（`.bin` / `.zplook`）；LUT 包由用户自行放入 SD 卡。`expanded-menu/lut/` 里是上游附带的示例清单/说明。

## 本版新增/修改的代码来源

- 屏幕校色模块 `expanded-menu/local/modules/a7r3_display_cal.c`：在本项目早期 A7R3A 校色实证（VPH PA `0xF3445000`、CCM A `+0x300`、3×33 LUT `+0x400`）基础上，参考 ZVE10-Plugin 的参数映射实现；经过多轮实机验证与 CCM 打包修正。
- 双显修复：`expanded-menu/local/modules/a7r3_dual_hud.c` 的 A7R3A `WID_HISTOGRAM=0xd9d2f364` 来自本仓库 `legacy-md3/docs/DUAL-HUD-PORT.md` 的候选实验；2380B payload 由 A7R3A `/usr/share/app/viewStlrec.uxc` 经 `host/gen_dual_hud_payload.py` 生成。
- SFX / 画幅遮罩的 A7R3A offsets 来自 `legacy-md3` 研究与 A7R3A libObj / viewUnified2 反汇编，详见 `docs/UPSTREAM-DELTA.md`。
- LUT 设备锁修复、校色 CCM 修复、macOS App 为本轮新增。

## 复现提示

`expanded-menu/` 是上游源码 + 本版修改的完整树；相对上游的改动可由 `docs/reports/A7R3A-expanded-menu-display-cal.patch` 查看（baseline `f026721`，含本地所有 commit）。更详细的设计/测算见 `docs/reports/` 与 `expanded-menu/docs/`。
