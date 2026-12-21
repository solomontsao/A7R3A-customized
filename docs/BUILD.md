# 构建说明（开发者）

## 现有构建产物

- `dist/addon_lut.so`：最终 ARM32 `.so`（v2.4.2，1,848,516 B，sha256 `56d757c3…6f06`）。
- `dist/a7r3_fl4_r3a.ko`：内核模块（v2.4.2，ABI 3，39,420 B，sha256 `8da261c0…1d52`；需冷启动）；`expanded-menu/dist/a7r3_fl4_r3a_probe.ko` 31,132 B。
- `dist/dual_hud_payload.bin`：双显 runtime payload（2,392 B，sha256 `9f32…`）；`.so` 已内嵌同一份 fallback。

## 源码结构

- `expanded-menu/local/`：本版改动模块与入口。
- `expanded-menu/build/`（未入库）：历史构建的工作目录；本次最终 `.so` 是从其中编译的。
- `expanded-menu/host/`：注入、payload 生成、部署脚本。
- `expanded-menu/vendor/`、`.toolchain/`、`kmod/` 等：上游 V1.80 内容。
- `legacy-md3/`：旧 MD3 研究源码，不是当前构建入口。

## 最终 .so 的编译要点（当前环境实际使用）

- 编译器：Zig cc 0.17.x（`python -m ziglang cc`），目标 `arm-linux-gnueabi`，`-mcpu=cortex_a9`。
- **必须 `-mfloat-abi=soft`**（不可用 `softfp`；VFP 指令会 SIGILL）。链接 `libcompiler_rt_pic.a` 提供 `__aeabi_d*` soft-float。
- `-shared -fPIC -O2 -nostdlib -ffreestanding -fno-builtin -fno-exceptions -fno-unwind-tables -fno-asynchronous-unwind-tables -fvisibility=hidden -DA7R3A_PB_NO_DISPTYPE`。
- 链接 `sysroot/{libc,libdl,libpthread}-2.11.2.so`（需自备自己相机 dump 的 glibc，不入库）。
- 源码清单：`local/a7r3a_entry.c local/a7r3a_stubs.c build/src/core/... build/src/modules/...`；
  必须包含 `a7r3_display_cal.c`、`a7r3_dual_hud.c`、`a7r3_shutter_sfx.c`、`a7r3_frame_mask.c`、`a7r3_lut.c` 等；
  `a7r3_display_cal_compat.c` 不再编译（已是说明性占位）。
- 链接后执行：
  ```bash
  python3 tools/so_doctor.py fix build/addon_lut.so
  python3 tools/undef_check.py build/addon_lut.so   # 强未定义必须 0
  ```
- 验证：`SDK_PF_BAD=0x0`、`SDK_IOCTL_RC=0x1`、`SDK_TAB7_INSTALLED=0x1`。

### 双显 payload 重新生成

```bash
cd expanded-menu
python3 host/gen_dual_hud_payload.py \
  --uxc /path/to/a7r3a-viewStlrec.uxc \
  --out build/dual_hud_payload.bin
# 可选：重新生成内嵌 fallback
python3 host/gen_dual_hud_payload.py --uxc /path/to/a7r3a-viewStlrec.uxc \
  --header --out local/modules/a7r3_dual_hud_payload.local.h
```
A7R3A UXC 位于相机 `/usr/share/app/viewStlrec.uxc`；本仓库不附带该固件文件。
生成需要 record slot 0x29 / 0x2a 的指纹匹配，失败会拒绝。

## 未解决的构建可复现问题（诚实说明）

- 上游 `build.ps1` 默认需要 `-P5`（未公开）；本版使用了本地已合并的 `build/src` + `local/modules/` 覆盖，**没有把 P5 合并流程整理成可从零复现的单命令**。
- `build.ps1` 中部分路径仍是原作者 Windows 路径；跨机重建需手动调整。
- `sysroot/` 不含 Sony glibc；必须从自己的相机提取。
- `expanded-menu/.toolchain/` 为上游追踪的工具链，体积较大；与本次最终构建并非完全一致，但保留在源码树中。
- App 打包使用了旧 `A7R3A-Injector.app` 的 Python 3.12 + Zig 运行时；`macos-app/src` 为 Swift/Python 源码，重新构建 bundle 需要该 runtime。


### v2.3 内核模块 ABI 3 构建要点

- 新版 `fl4.c/fl4_abi.h` 依赖 ABI 3（`FD_DETAIL`、`A7r3Detail`、snapshot detail）。
- 非-PIC ARM 目标使用系统 clang `--target=arm-none-eabi -mcpu=cortex-a9 -marm -mfloat-abi=soft -ffreestanding -fno-builtin -fno-pic -fno-pie ... -O2 -g0` 编译 `fl4.c/fl4_stubs.S/fl4_meta.S`；
  Zig `ld.lld -r` 链接 + `fix_flags.py`；新模块补了 `__aeabi_memcpy` 以满足 non-PIC 结构拷贝（否则 `Unknown symbol __aeabi_memcpy`）。
- **不能**用 Zig `arm-linux-gnueabi -fPIC` 直接产出内核模块：会报 `unknown relocation: 3`；旧版 `build.cmd` 的 Windows arm-none-eabi-gcc 路线仍可，但本机使用上述 clang 路线。
- 新 `.ko` 为 34,448 B；probe 31,132 B；ABI 3；`SDK_LUT_ABI=0x3`。
