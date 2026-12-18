# A7R3A ptrace/dlopen 注入探索状态

## 1. 只读 Service Terminal 探测（Lead，已实测）

| 项 | 值 |
|---|---|
| `pidof im.elf` | **155** |
| `comm` | `im.elf` |
| maps | 42,536 B |
| viewUnified2/libObj/libc/libdl/libBizFw/libInfraFsys | **全部映射** |
| `/tmp_bt` | tmpfs，rw，**1 MiB** |

结论：服务模式下 im.elf 就是菜单进程；ptrace + 远程 dlopen 的上下文存在。
先前 Factory JIT 看不到 viewUnified2，是因为跑在 Jiritsu/维护上下文。

## 2. `/tmp_bt` remount 实测（Lead）

- before：`size=1024k`
- `mount -o remount,size=16M /tmp_bt` → **成功**，`size=16384k`
- `mount -o remount,size=1024k /tmp_bt` → **回滚成功**，`size=1024k`
- BusyBox 无 `df` applet，容量以 `mount`/`/proc/mounts` 为准
- 未写 flash；仅 tmpfs mount 元数据，已恢复原状

## 3. inject-auditor 审计（D）

阻断项：

1. **keystone 在 macOS arm64 不可用**（无 arm64 dylib；PyPI 轮子仅 x86_64）→ 需
   `zig cc -c` + `zig ld.lld` 的 asm backend 回退；
2. PMCA 导入缺 `typeconstants`/`stringblock` 等打包问题 → 需最小 stub/修包；
3. macOS pyusb 无默认 libusb backend → 需显式注入 `libusb_package` backend；
4. `im.elf` PID：A7R3A = **155**，仓库硬编码 158；
5. `/tmp_bt` 只有 **1 MiB**，deploy 的 `need_kb` 必然超限 → 需先做 remount-to-16M 探针；
6. 机型检查对 `ILCE-7RM3A` 是 no-op（子串 `ILCE-7RM3`），不能依赖；
7. libdl `0xBB1/0xDED`、libc `0x24F78`、REQUIRED_IM_LIBS 均通过。

最小补丁建议：P1 PMCA stub、P2 libusb backend、P3 darwin claim、P4 PID=155、
P5 zig asm backend、P6 tmpfs 预留/remount、P7 build gate。

**Go/No-Go**：只读 terminal = GO；RAM 注入 = **NO-GO**，直到 P1+P4+P5 和 remount/no-op 注入链验证。

## 4. terminal-prober（E）

产出 `a7r3/tools/a7r3a_terminal_probe.py`（只读脚本，--switch/--restore/--self-test），
报告 schema、known-good（PID155/maps42536/tmp_bt1024K）已定义；`--check-api`/`--self-test` 通过。

## 5. imscan-builder（F）

产出：
- `payloads/im/a7r3a_imscan.c`
- `work/build/a7imscan.so`（**8,300 B**，SHA-256 `32d5cba64e033447…f732009`；ELF32 ARM ET_DYN，无 DT_NEEDED、无 DT_RELCOUNT，constructor，报告写 `/tmp_bt/a7glob.bin`）
- `tools/parse_imscan_report.py`（71/71 DWARF↔parser layout checks；`--selftest` OK）

用于注入 im.elf 后扫描 viewUnified2 root / ProcMgr（vptr `0x867C28`）候选。

## 6. 下一步

1. 在 A7R3A 上只读探测 `/tmp_bt` remount 到 16 MiB 的可行性（mount 状态变化，不写 flash）；
2. 实现 P1/P4/P5 最小补丁；
3. 用 benign no-op `.so` 验证 ptrace+dlopen 链；
4. 注入 `a7imscan.so`，解析 root/ProcMgr；
5. 填完常量，编译 native tab7，再考虑功能注入。

相机当前为 Mass Storage；本轮未写相机。

---

## 7. 本轮新增（2026-11-26 21:2x-21:4x）

### `/tmp_bt` remount 实测（Lead）

- before `size=1024k` → `mount -o remount,size=16M /tmp_bt` 成功 → `size=16384k`；
- 立即 `mount -o remount,size=1024k /tmp_bt` **回滚成功**；
- BusyBox 无 `df`，以 `mount`/`/proc/mounts` 为准；
- 仅 tmpfs 元数据变化，已恢复；无 flash 写入。

### PID/Zig 补丁（deploy-patcher）

- commit `8c1aac2`：PID 默认 **155**、`ILCE-7RM3A`/build 门禁、`/tmp_bt` 条件 remount、
  新增 `tools/ram_loader/asm_backend.py`（keystone → Zig/clang 回退）；
- 硬件无关测试：**53 tests OK**。

### benign no-op `.so`

- `work/build/benign_probe.so`：4,096 B，SHA-256 `ef7e5a5f…e62908`；
- 报告 `/tmp_bt/benign.bin`（64 B，magic `BENG`），解析器 `tools/parse_benign_report.py`；
- 静态验证通过，**未上机**。

### host 侧注入尝试与阻塞

- 在 VM 内切到服务模式（PID 155、终端已开），把 `0336` 交给 macOS 后，
  相机立即复位回 MSC（`054c:0d99`），service session 不能跨 VM→host 移交；
- macOS 不能从 MSC 自行 claim，故 host 侧 `deploy_ram.py` 无法保持服务模式；
- 因此 ptrace/dlopen **尚未执行**。

### 下一步

1. 在 **VM 内**运行 deploy（复制 repo + PMCA shim + keystone/Zig backend），保持 USB 全程在 VM；
2. 或实现 guest-side 预构建 helper 的注入链；
3. 先 benign_probe.so，后 a7imscan.so；全程只写 `/tmp_bt`，失败 reboot/清理回滚。

## 8. VM 内 deploy 尝试（本轮）

- 已打包到 VM：`/tmp/vmdeploy`（repo + PMCA 包 + `deploy_a7r3a_vm.py` + benign/a7imscan）；
- VM 内 `deploy_a7r3a_vm.py --help` **导入/参数正常**；
- VM Python 3.12 有 pyusb/Cryptodome，但**没有 keystone、没有 Zig、没有 ARM 交叉汇编器**；
- 尝试 `apt-get install clang lld`：下载长时间无进展（ports.ubuntu.com 极慢），已终止；
- Zig 官方下载 ~7 KB/s，不可行；
- 因此 deploy 的 ptrace/mmap/dlopen stub 无法在 VM 内生成，**benign 注入未执行**；
- 未写 `/tmp_bt`/Flash；相机恢复 Mass Storage。

## 9. 下一选项

1. 在 host 上构建 keystone/汇编器后随包送进 VM；
2. host 侧用宿主 Zig 生成 helper，VM 只负责 terminal RPC（host 需能调用 VM 的 shell）；
3. 离线安装 `binutils-arm-linux-gnueabi`/clang 到 VM。
