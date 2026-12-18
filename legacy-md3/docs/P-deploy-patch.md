# P — A7R3A 纯内存部署器补丁（本地代码 + 单元测试，未上相机）

日期：2026-11-26（UTC）　目标：**Sony ILCE-7RM3A**，firmware **1.00**，build `37161_01.2021032401`
作者：`deploy-patcher`（subagent）
分支/提交：`feat/a7r3a-offsets` @ **`8c1aac2ef36d70f55b5c1f3d9628afb9a7363bd5`**
状态：**代码 + 离线单测完成并已提交；未连接相机、未执行 USB/ptrace/dlopen、未写 `/tmp_bt`、未写 Flash。**

---

## 1. 约束与保留的 flash-zero 保护

本轮严格限定为「本地代码修改 + 无硬件单元测试」：

- 没有打开 USB、没有进入 Service Mode、没有执行任何相机命令；
- 所有远端命令在测试中均为 fake（`_FakeShell`），没有真实 `/tmp_bt`/Flash 写入；
- 以下既有保护**全部保留未改动**：
  - `/tmp_bt` 必须是 `tmpfs` 才允许继续（Flash 保护前置门）；
  - `/tmp_bt` 路径正则 + `..` 拒绝、上传体积 `MAX_TMPBT_UPLOAD_BYTES = 8 MiB`（**上传安全不改**）；
  - 目标插件必须 ELF32 LE、`ET_DYN`、`e_machine=40`、`MIN_SO_BYTES=4096 ~ MAX_SO_BYTES=4 MiB`；
  - 31 个热加载槽位检查、远程 `mmap2` 地址范围检查、`dlopen` 返回 NULL 检查；
  - 分支既有偏移不动：`LIBDL_DLOPEN_OFF=0xBB1`、`LIBDL_DLERROR_OFF=0xDED`、`LIBC_SVC_OFF=0x24F78`、`REQUIRED_IM_LIBS`。

## 2. 改动内容（对应任务 1–4）

### 2.1 `A7R3_IM_PID` / `--pid`（任务 1）

`tools/deploy_ram.py`：

- `DEFAULT_IM_PID = 155`（A7R3A 1.00 服务模式实测 PID；A7R3 v3.10 为 158）；
- 优先级：`--pid N` > `A7R3_IM_PID` > `155`；仍校验 `pidof im.elf` 唯一、`/proc/<pid>/comm == "im.elf"`；
- PID 不匹配时默认 **拒绝**，仅 `--force` 可跳过（保留显式 override 语义，不静默放过）。

### 2.2 ARM 汇编后端抽象（任务 2）

新增 `tools/ram_loader/asm_backend.py`（435 行）：

- `assemble_arm(src, base_addr, backend=None)`：返回与 keystone 相同契约的**裸 ARM 代码字节**（放在调用者指定基址）；
- 选择顺序：`keystone`（可 import 时默认）→ `zig` → `llvm`；`A7R3_ASM_BACKEND=auto|keystone|zig|llvm` 可强制；
- 外部汇编回退（本机 macOS arm64 实测可用）：
  1. 写临时 `.S` → `zig cc --target=arm-linux-gnueabi -c`（clang 集成汇编器；**不能**传 `-march=armv7-a`，zig cc 会报 CPU 错误）；
  2. 生成定位链接脚本：`. = <base>; .text : { *(.text*) }`；
  3. `zig ld.lld -T link.ld` → 解析输出 ELF 的 `.text`（校验 `sh_addr == base`）；
  4. 返回 `.text` 字节。绝对 label / `ldr rX,=sym` / `.ltorg` 字面池全部按基址重定位；
- 另含 `clang+ld.lld` 适配（`A7R3_LLVM_BIN`），以及 `A7R3_ZIG` / `A7R3_ZIG_PYTHON` 发现逻辑；
- **契约不变**：`wrap_arm_elf`（ET_EXEC / EM_ARM / e_entry=p_vaddr=0x10100 / p_offset=256 / p_filesz=文件-256）、`build_dlopen_stub_bytes`（0x210 blob，path@+0x100、res@+0x200、`bkpt #0` 动态查找且 `%4==0`、code≤0x100）、`build_remote_svc_elf`、`build_remote_dlopen_elf`、`build_mem_writer_elf`、`build_show_hex_elf` 全部继续可用；
- 窄回退的边界：基址必须 4 字节对齐；汇编输入若产生非 `.text` 的可分配节（如 `.rodata`）→ **显式报错（fail-closed）**，不静默截断；keystone 可用的主机继续走 keystone。

**zig 回退产物（本机，全部与基址/布局契约一致，可复现）：**

| 产物 | size | sha256 |
| --- | --- | --- |
| `sdk_show_hex.elf` | 1000 B | `c25ead800a253dbff1eed322d78dad31b3847528b6fc36b99faa5e32048593b5` |
| `sdk_mem_writer.elf` | 1464 B | `cc1336199ea5937421017b3c2591fd460ae1d303f6d9e089b1478e1ffadb984c` |
| `sdk_mmap` (`build_remote_svc_elf`) | 1305 B | `501fc407303198475301f3879f9392754695224a22bc872e2af09d1a4b072daa` |
| `sdk_dlopen` (`build_remote_dlopen_elf`) | 988 B | `4fdd1037d6095f2e9c34e2cc623aa712b4c043313f077901188f7ef56697e8e6` |
| `sdk_stub.bin` | 528 B | `7ca085cf3e21256a11c069bc914e3cc6502325c9e6d4ad6d1ba31067547ac93c`（code 72 B，trap=0x15B00034，字面池 `path/dlopen/res/dlerror` 全部绝对地址正确） |

### 2.3 `/tmp_bt` 容量检查（任务 3）

结合 Lead 的实测（`STATUS.md §2`：remount 16M 成功、可回滚；**BusyBox 没有 `df` applet**）：

- 容量证据：优先 `df -k /tmp_bt`（存在时取 free KB），否则解析 `/proc/mounts` 的 tmpfs `size=` 选项（`size=1024k` / `size=16M`）；二者都无 → `A7R3_TMPBT_KB` 兜底；
- remount **条件化**：`A7R3_TMPBT_REMOUNT=auto|always|never`（默认 `auto`：仅观测容量不足时才 remount）；
- 默认 remount 命令保留 Lead 已验证的字面量 `mount -o remount,size=16M /tmp_bt`（非默认值用 `size=<N>k`）；remount 后**回读 `/proc/mounts` 校验 size 是否生效**，失败即 raise；
- `A7R3_TMPBT_KB`（默认 16384）为 remount 目标 + 最后兜底容量；
- 容量公式保持 `need_kb = need_bytes // 1024 + 1024`（fail-closed 语义不变；上传体积/路径限制未改）。

### 2.4 PID / 机型 / 固件预检（任务 4）

- 机型：默认期望 **`ILCE-7RM3A`**，按完整 token 匹配（`ILCE-7RM3` 不再被误放行）；`A7R3_CAMERA_MODEL` / `--model` 可覆盖；
- 固件：因 PMCA 的 `SonySenserCamera` 实际**没有 `getModel`**（D 审计 §1.4），新增真实门禁 `check_camera_version()`：读 `/version.txt`（或 `/usr/version.txt`），要求含 **A7R3A build `37161_01.2021032401`** 或显式 `ILCE-7RM3A` token；A7R3 v3.10（`37113_08.2019110603`）会被拒绝，除非 `--force`；`A7R3_FW_BUILD` / `--build` 可覆盖；读不到 version 文件时仅警告并继续（不阻断可用性；PID 门禁仍是强制的）；
- **顺序**：`preflight_im_process()`（PID + comm + `REQUIRED_IM_LIBS` 映射）现在在**任何相机侧写操作之前**执行（`wake_lock`、`/tmp_bt` 上传、remount 都在其后）；终端预检从握手 `try/except` 中移出（`_run_terminal_preflight`），避免型号/固件拒绝被误判为终端握手失败而触发重认证。

### 2.5 工具链/文档/自检

- `.env.example`：新增 `A7R3_IM_PID`、`A7R3_CAMERA_MODEL`、`A7R3_FW_BUILD`、`A7R3_TMPBT_KB`、`A7R3_TMPBT_REMOUNT`、`A7R3_ASM_BACKEND`、`A7R3_ZIG*` 说明；
- `requirements.txt` / `docs/TOOLS_AND_BUILD.md`：keystone 标注为可选，新增 §2.3 A7R3A 部署开关表；
- `tools/a7r3_addon_console.py check`：keystone 状态改为真实探测，并新增“ARM 汇编后端”行（本机显示 `zig (0.17.1 via ...python -m ziglang)`）。

## 3. 文件清单（commit `8c1aac2`，10 files / +1774 −69）

| 文件 | 改动 | 行数 | sha256（提交后） |
| --- | --- | --- | --- |
| `tools/deploy_ram.py` | PID/型号/固件预检、容量检查、preflight 顺序 | 915 | `de05142fd1ec…` |
| `tools/ram_loader/asm_backend.py` | **新增** 汇编后端抽象 | 435 | `d11643a5dc43…` |
| `tools/ram_loader/build_ram_tools.py` | 3 个 builder 改用 `assemble_arm` | 881 | `f52c31892f84…` |
| `tools/ram_loader/build_mem_writer.py` | 同上 | 415 | `0a155031a06e…` |
| `tools/ram_loader/build_show_hex.py` | 同上 | 277 | `a36b57d8b476…` |
| `tests/test_deploy_ram_patch.py` | **新增** 53 个无硬件测试 | 881 | `feaeeeb56752…` |
| `tools/a7r3_addon_console.py` | 汇编后端自检 | 623 | `f6dfb95807ae…` |
| `.env.example` / `requirements.txt` / `docs/TOOLS_AND_BUILD.md` | 环境变量与文档 | 59 / 21 / 170 | 见 JSON |

## 4. 测试结果（全部无硬件）

```text
# zigvenv python 3.15.0（ziglang 可用，走 zig 回退）
python -m unittest discover -s tests -v
    Ran 53 tests in 6.44s — OK

# 系统 python3 3.15.0（无 ziglang：汇编相关测试自动 skip，其余逻辑测试仍全跑）
python -m unittest discover -s tests
    Ran 53 tests in 0.28s — OK (skipped=16)

python -m compileall -q tools tests          → COMPILEALL_OK
python tools/a7r3_addon_console.py check     → RC=0（ARM backend: zig OK；helpers OK）
python tools/ram_loader/build_mem_writer.py  → 1464 B OK
python tools/ram_loader/build_show_hex.py    → 1000 B OK
python tools/deploy_ram.py --help            → 显示 --pid/--model/--build
```

测试分布（53）：AsmBackend 8、BuilderContract 6、PID preflight 9、CameraModel 5、CameraVersion 6、TmpbtCapacity 16、DeployOrdering 1、DeployDryRun 2。覆盖：已知 stub 精确机器码（`0700a0e3 0170a0e3 000000ef`）与两次构建字节一致、label 绝对地址随基址变化、未知/不可用 backend 报错、`.rodata` 输入 fail-closed、五个 builder 的 ELF/ABI 契约与可复现性、PID/型号/固件门禁、`--force`、`/proc/mounts` size 解析与 remount 未生效/失败、上传安全不变、以及**完整 `cmd_deploy` 假相机 dry-run**（假 shell/backend，验证 preflight 在任何写之前、预检顺序、16M remount、dlopen 成功）。

> 说明：Lead 在补丁落盘的两步之间跑测试曾看到 3 failures / 7 errors（测试已切 `/proc/mounts`、deploy 尚未切），属于瞬时中间态；**提交后的最终树已全部重跑通过**（上方为 post-commit 证据）。

## 5. 剩余阻塞/风险（NO-GO 到实机之前）

1. **未上相机**：ptrace/dlopen 全链路仍未验证；仍需按仓库门禁用 benign no-op `.so` 做首次注入（B 任务产出）后，才可注入 imscan。
2. **macOS USB 通路不在本补丁**：PMCA stub / libusb backend / darwin claim（D 审计 P1–P3）未包含；建议继续走 Parallels Ubuntu VM。
3. **zig 回退的运行时依赖**：deploy 所用解释器必须能找到 zig（`python -m ziglang` 或 `A7R3_ZIG`）；本机系统 `python3` 无 ziglang，需 `A7R3_ZIG_PYTHON=a7r3/tools/zigvenv/bin/python` 或用 zigvenv python 运行 deploy。
4. **`/version.txt` 门禁 fail-open**：读不到时仅警告继续（避免未知 A7R3A 变体被卡死）；如需更严可改为 fail-closed。
5. **字节等价性**：zig/clang 回退与 keystone 语义/ABI/布局一致，但不保证逐字节相同（`movw/movt` vs 字面池）；各 builder 的 `bkpt` 查找与 wrapper 契约已按布局而非固定字节实现。本机无法验证 keystone 路径。
6. **容量余量**：16 MiB remount 已实测可行；当前 `need_kb` 仍只覆盖目标 `.so` + 1024 KB 预留（helpers 合计约 4.3 KB，远小于预留）。

## 6. 下一步建议

1. 在 VM 上用房内已认证的服务终端、以 `A7R3_IM_PID=155`（默认）跑 patched deploy 的只读阶段：观察日志应为 `来源 /proc/mounts，已 remount` + `可用 16384 KB`；
2. 先注入 benign no-op `.so` 验证 ptrace+dlopen 链（不写 Flash）；
3. 再注入 `a7imscan.so` 定位 viewUnified2 root / ProcMgr，回填 native tab7 偏移；
4. 任何相机侧发现（版本串/实际 `/version.txt` 内容/df applet 有无）回填到本文件与 JSON。

---

复现命令：

```bash
cd repos/a7r3-ram-extension-menu
Z=../../a7r3/tools/zigvenv/bin/python        # 相对 default-workspace 的 zigvenv
$Z -m unittest discover -s tests -v         # 53 passed
$Z tools/deploy_ram.py --help
$Z tools/a7r3_addon_console.py check
```
