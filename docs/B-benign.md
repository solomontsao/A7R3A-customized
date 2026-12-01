# B — A7R3A 良性 no-op 注入链验证载荷（`benign_probe.so`）

> 状态：**本地构建 + 静态验证完成；未上机、未连接相机、未执行 USB/ptrace/dlopen、未部署、未写任何设备。**
> 目标：Sony **ILCE-7RM3A**，firmware **1.00**（build `37161_01.2021032401`），service mode 下
> `im.elf` 菜单进程（lead 只读实测 **PID 155**）。
> 目的：在注入真正的扫描器 `a7imscan.so`（见 `F-imscan.md`）或 WIP native tab7 之前，先用一个
> **最小、良性、可判定**的构造函数验证整条纯 RAM 注入链：
> `ptrace + remote mmap2 + dlopen("/tmp_bt/addon_ram*.so")` → 构造函数执行 → 报告写回 `/tmp_bt`
> → 主机侧解析判定 → 清理与回滚。B 通过之前，**不要**注入 F 或任何功能性 addon。

## 1. 产物

| 文件 | 说明 |
|---|---|
| `payloads/im/benign_probe.c` | 载荷源码（freestanding、raw syscall、constructor），12,226 B，SHA-256 `29fcc3053043d39c942241b03a2c04e31421fb15446ee45a4b17ecb106b82d73` |
| `work/build/benign_probe.so` | 构建产物，**4,096 B**，SHA-256 `ef7e5a5f5c8e98b6c30f8b91fb77d687ac5fafff50c3d9feb3d83304f3e62908`，MD5 `1092f37d1033fae4875ed5fc0e0e9df2` |
| `tools/parse_benign_report.py` | 报告解析器（JSON / 摘要 / `--assert-ok` / `--selftest`），20,482 B，SHA-256 `1158ef52a50c4e9c58d858e937b0b7c3e0e0282a75e68e063d928bd031f2bb4c` |
| `work/r3a-inject/B-benign.md` | 本文件（注入链验证 checklist） |
| `work/r3a-inject/B-benign.json` | 机器可读规格（ELF 事实、报告布局、checklist、风险） |

产物通过仓库既有的纯 RAM 注入链加载（`repos/a7r3-ram-extension-menu/tools/deploy_ram.py`：
`ptrace + remote mmap2 + dlopen("/tmp_bt/addon_ram*.so")`）。构造函数只写 `/tmp_bt/benign.bin`
（tmpfs），随即返回；不 `unlink` 自己、不 `dlclose`、不碰 `/usr`/Flash。

## 2. 构建

在 a7r3 工作根目录执行（与 `work/build/a7imscan.so` **完全相同的 Zig 命令模式**，
只替换输入/输出文件名）：

```sh
tools/zigvenv/bin/python -m ziglang cc --target=arm-linux-gnueabi \
  -mcpu=generic -fPIC -Os -ffreestanding -fno-builtin \
  -fno-unwind-tables -fno-asynchronous-unwind-tables -nostdlib -shared \
  -Wl,--no-undefined -Wl,-z,noexecstack \
  -o work/build/benign_probe.so payloads/im/benign_probe.c
```

* 工具链：`tools/zigvenv` 内 `ziglang`（Python 模块方式，clang/lld）；构建**确定性**，重复构建
  SHA-256 不变。
* 告警检查（不作为交付命令，仅验证）：同一命令加 `-Wall -Wextra` 构建零告警，产物 SHA-256 与
  交付物一致。
* **4096 B 下限与 padding 说明（重要）**：仓库
  `tools/deploy_ram.py` 的 `validate_arm32_shared_elf()` 要求 `MIN_SO_BYTES = 4096 <= size <= 4 MiB`，
  而本载荷真实代码在 `-Os` 下只有 2,300 B，会被 deploy 在上传前拒绝。为**不修改仓库源码**，
  源码里加了一段 1,796 B 的**只读 banner padding**（`.rodata`，`__attribute__((used, retain))`，
  否则会被 lld 的 section GC 丢弃），把产物精确垫到 4,096 B：
  * padding 从不被执行、从不被构造函数读取，不导出符号，不影响任何运行语义；
  * 4,096 B 仍远小于任务的 8 KiB 上限，也远小于 tmpfs 容量；
  * 若将来修改源码导致尺寸变化，需要重调 `BNG_PAD_LEN` 并重新验证 ≥4,096 B；
  * `retain` = LLVM `SHF_GNU_RETAIN`，若换工具链需重新确认 padding 未被丢弃（产物尺寸检查）。
* 载荷不链接 libc/编译器运行时：`-nostdlib`、无 `DT_NEEDED`、`.dynsym` 无未定义符号。

## 3. ELF 静态验证（pyelftools 读取最终产物）

| 检查项 | 结果 |
|---|---|
| 文件大小 | **4,096 B**（真实代码 2,300 B + 只读 padding 1,796 B） |
| EI_CLASS / EI_DATA | `ELFCLASS32` / `ELFDATA2LSB` |
| e_type / e_machine | `ET_DYN` / `EM_ARM` (40) |
| `DT_NEEDED` | **无**（不依赖 libc/libdl/libgcc） |
| `.dynsym` 未定义符号 | **0**（dynsym 仅 null + 已定义 `benign_probe_ctor`） |
| `DT_TEXTREL` | 无 |
| `DT_RELCOUNT` | **无**（见下“加载器兼容”） |
| `DT_FLAGS` / `DT_FLAGS_1` | `BIND_NOW`（8）/ `NOW`（1），与仓库 addon 一致 |
| 构造函数 | `.init_array` 1 项（`0x20c1c`），1 条 `R_ARM_ABS32` → 已导出符号 `benign_probe_ctor`（`0x108fc`，`.text` R-X `PT_LOAD`） |
| 动态重定位 | `.rel.dyn` 仅 8 B（1 条 `R_ARM_ABS32`，指向 `benign_probe_ctor`） |
| `PT_GNU_STACK` | flags=6（RW，**不可执行**） |
| `.text` / `.rodata` / `.bss` | 800 B（R-X）/ 1,831 B（R，含 padding）/ 128 B（RW，两个 64 B 报告结构） |
| 仓库 deploy 预检 | **实际调用**当前工作树 `tools/deploy_ram.py::validate_arm32_shared_elf()` 通过：4,096 B 在 `[4096, 4 MiB]`，ELF32 LE、`ET_DYN`、`EM_ARM` |
| 编译器告警 | `-Wall -Wextra` 零告警 |

**加载器兼容**（与 F 相同）：A7R3 系固件 glibc 2.11.2 的 `ld.so` 在加载
“BIND_NOW + `DT_RELCOUNT`”共享库时会崩溃（`repos/a7r3-ram-extension-menu/docs/LESSONS_LEARNED.md` 2.1）。
常规解法 `-Wl,-z,nocombreloc` 不被 zig 的 lld 接受，因此把构造函数**导出**（`visibility("default")`、
非 static），clang/lld 就把 `.init_array` 填成对自身符号的 `R_ARM_ABS32` 而非 `R_ARM_RELATIVE`，
lld 因而不产生 `DT_RELCOUNT`。构建命令保持任务要求原样。

## 4. 运行语义与安全边界

* 入口：`__attribute__((visibility("default"))) __attribute__((constructor)) void benign_probe_ctor(void)`；
  无参数、无返回值、无 libc 调用，`dlopen` 过程中同步执行。
* 构造函数只做三件事，随后立即返回（无 sleep、无线程、无信号、无 ptrace、无外部内存写）：
  1. 尝试 `open/read /tmp_bt/benign.bin`（O_RDONLY）读取**上一次**报告，用于计数器延续；
  2. `open/read /proc/self/comm` 记录进程名（期望 `im.elf`）；
  3. `open(O_WRONLY|O_CREAT|O_TRUNC,0600)` + 写 64 B 固定报告 + `fsync` + `close`。
* **唯一写入路径是 `/tmp_bt/benign.bin`（tmpfs，RAM）**。与 F 的 `a7imscan.so` 不同，本载荷
  **故意没有 `/tmp` 回退、也没有 `mkdir /tmp_bt` 回退**：`/tmp` 在 A7R3A 上是 vfat（`nflasha10`，
  **Flash**），mkdir 也会落 Flash。因此 `/tmp_bt` 打不开时报告写不出去、载荷 fail-closed，
  绝不退化成 Flash 写。
* **不删除自己**：不调用 `unlink`/`dlclose`；注入器保持映射。重复注入由仓库递增
  `addon_ram_N.so` 文件名触发构造函数重新执行。
* 不创建/修改 `/tmp_bt/addon_open`、`/tmp_bt/addon_arm`、`/tmp_bt/addon.log` 等 addon 控制文件，
  对菜单进程没有行为副作用（deploy 结束时 `tail /tmp_bt/addon.log` 显示 `(no log)` 属**预期**）。
* 计数器：每次构造函数成功运行把 `counter` 加 1（读取上一份报告并校验 magic/version/size；
  无上一份则为 1，并置 `first_run`）。tmpfs 在重启后清空 → 计数从 1 重新开始；删除
  `/tmp_bt/benign.bin` 也会重置。重复注入得到 1、2、3… 即证明“每次 dlopen 都真正执行了 ctor”。
* 反汇编核对（capstone）：构造函数共 **12 条 `svc`、0 条 `bl/blx`**，顺序为
  `getpid(20) → gettid(224) → open(5)/read(3)/close(6) ×2 → open(5)/write(4)/fsync(118)/close(6)`，
  与源码逐项对应；无 PLT、无 libc 符号引用。

## 5. 报告格式（v1，64 字节，小端）

```
offset 0   header  64 B   16 x u32（其中 comm 占 16 B）
total              64 B
```

| off | 字段 | 含义 |
|---:|---|---|
| 0 | `magic` | `0x42454E47`（“BENG” big-endian spelling；LE 文件字节 `47 4e 45 42`） |
| 4 | `version` | 1 |
| 8 | `size` | 64 |
| 12 | `status` | 错误/诊断位（见 5.2；0 = 干净的一次运行） |
| 16 | `pid` | 构造函数所在进程（期望 **155**） |
| 20 | `tid` | 构造函数所在线程（正常应与 pid 相等） |
| 24 | `counter` | 调用计数：首次注入 = 1，之后每次 +1 |
| 28 | `prev_counter` | 上次报告中读到的 counter（无/非法 = 0） |
| 32 | `comm[16]` | `/proc/self/comm`（期望 `im.elf`），NUL 补齐 |
| 48 | `flags` | 成功/信息位（见 5.1） |
| 52 | `report_len` | 64 |
| 56 | `path_id` | 固定 0 = `/tmp_bt/benign.bin`（本载荷无回退路径） |
| 60 | `build_id` | `0x20261126` |

### 5.1 `flags`

| bit | 名称 | 含义 |
|---:|---|---|
| 0 | `report_written` | 64 B 报告完整写入（**核心成功位**） |
| 1 | `comm_read_ok` | `/proc/self/comm` 读取成功 |
| 2 | `prev_report_valid` | 读到了合法且版本匹配的上一份报告（计数器延续） |
| 3 | `first_run` | 本 boot 首次运行（counter=1） |

### 5.2 `status`

| bit | 名称 | 含义 |
|---:|---|---|
| 0x0001 | `report_open_failed` | `/tmp_bt/benign.bin` 打不开（tmpfs 未挂载/只读） |
| 0x0002 | `report_write_failed` | 写入短写/失败 |
| 0x0004 | `report_fsync_failed` | `fsync` 失败 |
| 0x0008 | `prev_report_read_failed` | 上一份报告存在但读取失败 |
| 0x0010 | `prev_report_short` | 上一份报告长度不足 64 B |
| 0x0020 | `prev_report_bad` | 上一份报告 magic/version/size 不匹配 |
| 0x0040 | `counter_overflow` | u32 计数器回绕（实际不会发生） |

判定：`status==0` 且 `flags.report_written==1` 且 `magic/version/size/pid/comm` 符合预期，
才算一次成功的注入链验证。

## 6. 解析器

```sh
# 人类可读摘要 + 完整 JSON
tools/zigvenv/bin/python tools/parse_benign_report.py benign.bin

# 仅 JSON / 写入文件
tools/zigvenv/bin/python tools/parse_benign_report.py benign.bin --json
tools/zigvenv/bin/python tools/parse_benign_report.py benign.bin --out benign.json

# 注入链断言（最常用）：结构合法 + 标记写成功 + status==0 + pid/comm 符合
tools/zigvenv/bin/python tools/parse_benign_report.py benign.bin \
  --expect-pid 155 --expect-comm im.elf --assert-ok

# 无相机时的布局/逻辑自检（合成报告 → 解析 → 断言，覆盖 13 个错误路径）
tools/zigvenv/bin/python tools/parse_benign_report.py --selftest
```

退出码：`0` 解析完成；`3` `--assert-ok` 不满足（stderr 给出原因）；`2` 报告不可读。
JSON 关键字段：`header`（magic/version/size/pid/tid/counter/prev_counter/comm/flags/status/
report_path/build_id）、`verdict`（`report_written`、`status_ok`、`process_is_im_elf`、
`counter_continued`、`pid_expected_ok`、`comm_expected_ok`、`acceptable`、`reasons`）。

## 7. 注入链验证 checklist

> 相机当前为 Mass Storage；本文件所有内容均为本地文件工作。**执行 checklist 时只允许写 `/tmp_bt`。**

### 7.1 前置条件（全部满足才可动手；任一不满足 → 中止，见 7.7）

| # | 条件 | 验证命令 / 依据 |
|---|---|---|
| C1 | 主机环境就绪：`a7r3/tools/zigvenv` python 可用；D 审计的最小补丁 **D-P1**（PMCA 可选依赖 stub）、**D-P2**（macOS 显式 libusb backend）、**D-P3**（darwin claim，如需要）、**D-P5**（keystone 回退到 zig asm）已就位 | `deploy_ram.py` 能跑过 `require_usb_runtime()`；`python -c "import pmca.commands.usb"` 不抛 `typeconstants`；`ctypes` 找不到 `libusb` 时用 `libusb_package` backend |
| C2 | 相机处于 **Service Mode `054C:0336`**，terminal shell 可读写，且是 **root** | terminal 执行 `id` → `uid=0(root)`；`echo PING` 有回显 |
| C3 | 菜单进程唯一且正确：`pidof im.elf` 恰好 1 个数字 token；`/proc/<pid>/comm` == `im.elf`；PID == **155**（本 boot 基线） | terminal：`/bin/busybox pidof im.elf`、`/bin/busybox cat /proc/155/comm` |
| C4 | `im.elf` maps 含全部 6 个必需库：`libc-2.11.2.so`、`libdl-2.11.2.so`、`libObj.so`、`viewUnified2.so`、`libBizFw.so`、`libInfraFsys.so` | `cat /proc/155/maps`，逐项 `r-xp` 行存在（lead 已实测全部存在） |
| C5 | `/tmp_bt` 为 **tmpfs** 且 rw；**remount 16M 探针必须先通过** | `grep ' /tmp_bt ' /proc/mounts` 显示 `tmpfs`；`mount -o remount,size=16M /tmp_bt`；`df -k /tmp_bt` 的 avail **≥ 1028 KB**（deploy `need_kb = 4096//1024 + 1024 = 1028`）。当前工作树 deploy 在 auto 模式下会先测 `df`、不足时自行 remount 到 16M 再复查（`A7R3_TMPBT_REMOUNT`/`A7R3_TMPBT_KB` 可调），但**相机是否允许 remount 仍未实测（pending）**：remount 失败时原始 1 MiB（1024 KB）< 1028 KB，deploy 必拒绝；不得手工上传绕过。 |
| C6 | 产物与上传字节一致：host 侧 `shasum -a 256` / `md5` 与本文件 §1 一致 | `shasum -a 256 work/build/benign_probe.so` == `ef7e5a5f…`；MD5 == `1092f37d1033fae4875ed5fc0e0e9df2` |
| C7 | 只读基线快照已保存：注入前 `/proc/155/maps`、`df -k /tmp_bt`、`/tmp_bt` 现有文件列表 | 保存到 `work/r3a-inject/terminal/`，作为清理/回滚对照 |
| C8 | 写边界确认：**唯一可写目录 = `/tmp_bt`**；`/tmp` 是 vfat（Flash）、`/usr` ext2 ro，均不得写 | `grep ' /tmp ' /proc/mounts` 显示 vfat / `nflasha10`；任何命令不得出现 `> /tmp/...` |

### 7.2 上传路径与上传

* 上传目标只允许 `/tmp_bt/addon_ram.so` 或 `/tmp_bt/addon_ram_<2..31>.so`（`deploy_ram.py` 的
  `TMPBT_PATH_RE` 只接受 `/tmp_bt/<文件名>`）；deploy 会自动选择 maps 中未出现的最小槽位。
* 推荐执行（PID 已按 D 审计的 PID 补丁 **D-P4** 改为 155 时；`--force` 仅作临时手段）：

```sh
WS=/Users/solomoncao/Documents/deepseek-harness/default-workspace
cd "$WS/repos/a7r3-ram-extension-menu"
"$WS/a7r3/tools/zigvenv/bin/python" tools/deploy_ram.py deploy \
  --so "$WS/a7r3/work/build/benign_probe.so"
# 若仓库 PID 检查仍硬编码 158 且暂无 D-P4 PID 补丁（只绕过 PID，不放宽 tmpfs/ELF/mmap/dlopen 检查）：
# ... tools/deploy_ram.py deploy --force --so .../benign_probe.so
```

* deploy 会：校验 ELF/大小 → `check_tmpbt_space`（tmpfs + remount 16M + df 余量）→ 校验 PID
  与必需库 → 上传 `sdk_show_hex`/`sdk_mem_writer` 等 helper 到 `/tmp_bt` → 选 `addon_ram*` 槽位 →
  MD5 双端校验上传 `benign_probe.so` → `chmod 700`。
* 期望的上传后证据（记入 run log）：

```sh
/bin/busybox ls -l /tmp_bt
/bin/busybox md5sum /tmp_bt/addon_ram*.so        # 必须 == 1092f37d1033fae4875ed5fc0e0e9df2
```

* 说明：deploy 另会执行 `echo -n 'keepalive' > /sys/power/wake_lock`（电源状态，RAM 语义，
  非 Flash），以及为远程 syscall 写入 `/tmp_bt/sdk_*` helper；这些都属于既有注入链的既定行为。
* 当前工作树 `deploy_ram.py` 已含并发补丁（PID/model/tmpfs 选项，如 `--pid`、`A7R3_TMPBT_KB`），
  本 checklist 不依赖具体补丁版本：无论用默认 PID=155 补丁版还是旧版+`--force`，判定标准不变。

### 7.3 dlopen 调用

* `deploy_ram.py` 通过 ptrace 在 `im.elf` 内执行：
  1. `mmap2(NULL, 0x10000, PROT_READ|WRITE|EXEC, MAP_PRIVATE|MAP_ANONYMOUS, -1, 0)`（远程 syscall）；
  2. 把包含 `dlopen(path, RTLD_NOW=2)` 的 ARM stub 写入映射页（`RTLD_NOW`，见
     `ram_loader/build_ram_tools.py::build_dlopen_stub_bytes`），`cacheflush(0xF0002)`；
  3. 通过 `libdl-2.11.2.so` 基址 + `0xBB1`（`dlopen`）/`0xDED`（`dlerror`，A7R3A 与 R3 相同）调用，
     `bkpt` 回传 handle；
  4. 读回 handle，非 0 才算加载成功；最后 `munmap` 临时页。
* 构造函数在 `dlopen` 返回前同步执行完毕（写报告后立即返回），因此 deploy 的 `sleep(0.8)`
  之后报告一定已落盘。
* 期望输出：`[+] dlopen(/tmp_bt/addon_ram.so) -> handle=0x........`（handle 非 0）。
  `tail /tmp_bt/addon.log` 显示 `(no log)` 属预期（本载荷不写 addon 日志，见 §4）。

### 7.4 报告取回与判定

terminal 侧（64 B，字节精确取回；不要依赖命令回显）：

```sh
/bin/busybox ls -l /tmp_bt/benign.bin                 # 期望 64
/bin/busybox md5sum /tmp_bt/benign.bin
/bin/busybox od -An -tx1 -v /tmp_bt/benign.bin        # 100% 十六进制，按空白切分后 bytes.fromhex
```

取回方式任选一种**字节精确**通道（均可，注意不要按文本行丢前导零）：
`busybox od -An -tx1 -v` / `busybox base64` / PMCA `readFile` + 双端 MD5（仓库
`read_camera_file_verified()` 同款校验）。主机保存为 `benign.bin` 后（`$WS` 同 §7.2）：

```sh
"$WS/a7r3/tools/zigvenv/bin/python" "$WS/a7r3/tools/parse_benign_report.py" \
  benign.bin --expect-pid 155 --expect-comm im.elf --assert-ok --out benign.json
```

判定矩阵：

| 检查 | 首次注入期望 | 第二次注入期望 |
|---|---|---|
| 文件大小 | 64 B | 64 B |
| `magic` | `0x42454e47` | 同 |
| `version` / `size` / `report_len` | 1 / 64 / 64 | 同 |
| `pid` / `tid` | 155 / 155（tid 至少应存在） | 155 / 155 |
| `comm` | `im.elf` | `im.elf` |
| `counter` / `prev_counter` | **1** / 0 | **2** / 1 |
| `flags` | `report_written \| comm_read_ok \| first_run` | `report_written \| comm_read_ok \| prev_report_valid` |
| `status` | **0** | **0** |
| `path_id` | 0（`/tmp_bt/benign.bin`） | 0 |

两次注入均 PASS（含计数器延续）才证明“上传 → ptrace → dlopen → 构造函数执行 → 报告写回 →
主机解析”整链闭环。**不要在两次注入之间删除 `/tmp_bt/benign.bin`**（否则计数器无法延续，
第二次应期望 counter=1 + first_run）。

### 7.5 清理

1. 先取回并保存报告（`benign.bin` + `benign.json`），再清理。
2. `/bin/busybox rm -f /tmp_bt/*`，删除本次注入的全部 RAM 文件（报告、`addon_ram*.so`、
   `sdk_*` helper、`sdk_stub.bin` 等）。
3. 验证：`/bin/busybox ls -la /tmp_bt` 为空；`df -k /tmp_bt` 余量恢复。
4. 注意：`rm` 删除已映射的 `addon_ram*.so` 是安全的——本载荷不读自身文件、不轮询控制文件；
   映射会保留到重启，但**不构成功能副作用**（不要指望删除文件来卸载代码）。
5. mount 尺寸：deploy 把 `/tmp_bt` remount 成 16 MiB 属 RAM-only 挂载选项变化；可保持到重启，
   也可 `mount -o remount,size=1024k /tmp_bt` 恢复（如恢复失败直接跳过，重启会还原）。
6. 主机侧：只保留证据文件；不修改仓库源码；不产生 `/tmp/...` 之外的设备写入。

### 7.6 回滚

* **回滚 = 重启相机**（关机/拔电池再开机）。`/tmp_bt` 是 tmpfs，重启即清空；本次注入只写
  过 tmpfs + 内存映射，**没有任何 Flash/`/usr`/固件写入**，因此无需卸载或还原步骤。
* 重启后验证：`/bin/busybox ls -la /tmp_bt`（空/原始状态）、`/bin/busybox pidof im.elf`、
  `/proc/<pid>/comm`、maps 行数与基线一致；如仍不放心，重跑只读探针
  `a7r3/tools/a7r3a_terminal_probe.py` 与注入前 known-good 对比。
* **重启后 `im.elf` PID 可能不再是 155** —— 下一次注入前必须重新记录 PID 基线并更新
  `--expect-pid` / D-P4 补丁值。
* 若相机菜单出现异常（理论上不应发生）：关机重启即可恢复；不要执行任何 flash 修复动作。

### 7.7 中止条件（Abort）

任一命中即**停止注入链**，记录证据，必要时重启回滚：

| # | 中止条件 | 处置 |
|---|---|---|
| A1 | 主机依赖/D-P1/D-P2/D-P3/D-P5 未就绪（import 失败、无 libusb backend、keystone 不可用） | 不打开 USB；先修主机环境 |
| A2 | 相机不在 service mode，或 terminal 不可用，或 `id` 非 root | 停止，留在 MSC 或先修终端 |
| A3 | `pidof im.elf` 不是恰好 1 个 token，或 `/proc/<pid>/comm` != `im.elf` | 停止，重新探测 |
| A4 | PID != 155 且未按本 boot 重新基线/PID 检查未适配 | 停止；不要用 `--force` 掩盖未知进程状态（除非确认只是 PID 差异） |
| A5 | 6 个必需库任一缺失 | **停止**；不得用 `--force` 跳过必需库检查 |
| A6 | `/tmp_bt` 不是 tmpfs 或不可写 | **立即停止**（Flash 保护；绝不改写到 `/tmp` 或其它路径） |
| A7 | remount 16M 未生效或 `df` avail < 1028 KB | **停止**；不要手工上传/绕过 `check_tmpbt_space` |
| A8 | 上传后 `md5sum /tmp_bt/addon_ram*.so` != `1092f37d…`（重试仍不一致） | 删除已上传文件，停止 |
| A9 | `sdk_mmap` 失败，或返回地址为 0/非 4 KB 对齐/≥`0xBF000000` | deploy 会自行抛错；停止，重启后重试一次 |
| A10 | `sdk_dlopen` 返回码非 0，或 handle == 0，或输出 `remote_dlopen failed`/`dlopen returned NULL` | 停止；先看 dlerror/handle 证据；**不要**盲目重复注入 |
| A11 | dlopen 成功但 `/tmp_bt/benign.bin` 不存在 | 停止；检查 maps 中是否有 `addon_ram*.so` 映射来区分“未加载/ctor 未执行/报告写失败” |
| A12 | 报告存在但 magic/version/size/pid/comm 不符 | 停止；保存原始 hex，不要继续注入 F |
| A13 | 报告 `status != 0`（open/write/fsync 等错误） | 停止并诊断（如 `/tmp_bt` 在 ctor 执行时不可写） |
| A14 | 第二次注入计数器未按 +1 延续 | 停止；看 maps 槽位/是否复用缓存映射，重启后再试 |
| A15 | maps 中 `addon_ram.so` ~ `addon_ram_31.so` 全部占用 | 重启相机（deploy 自带的 31 槽位保护） |
| A16 | terminal 超时、菜单卡顿/崩溃、USB 异常、相机意外重启 | 停止；断电重启并重新基线 |
| A17 | 需要写 `/tmp_bt` 之外的任何路径（尤其 `/tmp`、`/usr`、Flash） | **按策略中止**；本链只允许 tmpfs |
| A18 | 连续 2 次尝试仍失败 | 停止并回传全部证据（deploy stdout、maps、`ls -l /tmp_bt`、报告 hex），不要反复刷机/重启 |

### 7.8 通过判据（GO 条件）

1. 首次注入：报告 PASS（§7.4 矩阵左列，counter=1、first_run、status=0）；
2. 第二次注入：报告 PASS（counter=2、prev_counter=1、prev_report_valid、status=0）；
3. deploy 输出 dlopen handle 非 0，且上传 MD5 双端一致；
4. `rm /tmp_bt/*` 后 `ls /tmp_bt` 为空；
5. 重启后相机正常启动、`/tmp_bt` 清空、无 Flash 相关写入。

**以上全部通过后才 GO 注入 `a7imscan.so`（F）；任一项失败 = 注入链未验证，NO-GO。**

## 8. 本机验证记录

1. 用 §2 给定命令构建成功，产物 `work/build/benign_probe.so`（4,096 B；SHA-256/MD5 见 §1）；
   重复构建哈希一致。
2. `-Wall -Wextra` 构建零告警，且产物与交付物 SHA-256 完全一致（确定性构建）。
3. pyelftools 校验：ELF32 LE / `ET_DYN` / `EM_ARM`、无 `DT_NEEDED`、0 未定义符号、无 `TEXTREL`、
   无 `DT_RELCOUNT`、`DT_FLAGS=BIND_NOW`、`.init_array` 1 条 `R_ARM_ABS32` → 已导出
   `benign_probe_ctor`（`0x108fc`，R-X `PT_LOAD`）、`GNU_STACK` flags=6 不可执行。
4. **实际调用**当前工作树仓库 `tools/deploy_ram.py::validate_arm32_shared_elf()`：4,096 B ∈ [4096, 4 MiB]、
   ELF32 LE、`ET_DYN`、`EM_ARM` → **通过**（该函数返回值即待上传 bytes，SHA-256 与 §1 一致）；
   同时实测其 `need_kb = 4096//1024 + 1024 = 1028`、`DEFAULT_TMPBT_KB = 16384`。
5. capstone 反汇编构造函数：12 条 `svc`、0 条 `bl/blx`；`svc` 前 `r7` 依次为
   `0x14/0xE0/0x5/0x3/0x6/0x5/0x3/0x6/0x5/0x4/0x76/0x6`，与源码三步骤逐项对应。
6. 源码内 `_Static_assert`（编译期）固定报告结构大小 64 与各字段偏移（0/4/8/12/16/20/24/28/
   32/48/52/56/60），布局与解析器常量一致，编译失败即暴露漂移。
7. 解析器 `--selftest` 通过（合成报告 → 解析断言；首次/第二次注入、`--expect-pid/--expect-comm`、
   status 位、report_written 缺失、空/短/长/坏 magic/坏 version/坏 size/坏 path_id/计数不连续
   等 13 条错误路径；CLI `--assert-ok` 返回 0 / 3 的行为也一并断言）。
8. **主机侧逻辑仿真**（本地、无相机）：把源码的 raw syscall 层替换为等价 libc 调用的副本在主机
   编译运行（临时文件，未入库），构造函数经 `.init_array` 真实执行 3 次；报告依次为
   `counter=1/2/3`、`prev_counter=0/1/2`、flags 从 `first_run` 变为 `prev_report_valid`、
   `status=0`、`comm` 正确解析为 `im.elf`、文件恰为 64 B；解析器对这三份**真实载荷输出字节**
   均 `--assert-ok` 通过。另验证两条边界：报告目录不存在时构造函数不崩、不建目录、不写别处
   （fail-closed）；上一份报告被破坏时置 `status.prev_report_bad(0x20)` 且 counter 重置为 1
   （解析器判 unacceptable，按 A13 中止）。
9. **未验证**：ARM32 产物本身未在相机上执行（无 USB、无部署、无 qemu ARM 运行环境）；
   `/tmp_bt` remount 16M 探针仍未实测。§8.8 的主机仿真验证的是源码逻辑与报告格式，不是 ARM 机器码。

## 9. 风险与限制

1. **4096 B padding 依赖**：产物靠 1,796 B 只读 banner 才达到仓库 `MIN_SO_BYTES`。若改源码/换
   工具链导致 padding 被 GC 或尺寸变化，deploy 会在上传前拒绝；构建后必须复核 ≥4,096 B（本文件
   §1/§3）。padding 本身不可执行、不被读取。
2. **仓库 deploy 仍需主机补丁**：B 只验证注入链本身，不解决 D 审计的 D-P1/D-P2/D-P3/D-P5（PMCA 导入、
   libusb backend、darwin claim、keystone 回退）；这些不过，`deploy_ram.py` 连 USB 都打不开。
3. **remount 16M pending**：原 /tmp_bt 仅 1 MiB，deploy 的 `need_kb=1028` 恒 >1024 → 不 remount
   必失败；当前工作树 deploy 的 auto 模式会自动尝试 remount 到 16M，但 remount 是否被相机允许
   **仍未实测**。若相机不允许 remount，本链无法用仓库 deploy 验证；**不得**通过写 `/tmp`
   或放宽 tmpfs 检查来绕过（Flash 保护优先）。
4. **PID 155 是单 boot 观测值**：重启后可能变化；硬编码 158/155 都会随 boot 漂移，每次注入前
   重新记录基线。
5. **dlopen 槽位 31 个**：每次注入占一个 `addon_ram_N.so`；用完必须重启（deploy 有保护）。
   本载荷不 `unlink` 自身，符合注入器“保持映射”模型。
6. **报告取回必须字节精确**：terminal 是文本/回显协议，必须用 `od -An -tx1 -v`/base64 等
   无损通道并校验 64 B 与 MD5；不要从命令回显里截取，不要按文本行丢前导零。
7. **加载器兼容性**：依赖导出构造函数规避 `DT_RELCOUNT`（同 F）。若换构建工具链，必须重新
   检查 `DT_RELCOUNT` 与 `.init_array` 重定位，否则 glibc 2.11.2 `ld.so` 可能崩溃。
8. **构造上下文**：dlopen 在注入线程（经 ptrace 重定向的 im.elf 线程）上同步执行构造函数；
   载荷只用极小栈（16 B buffer + 少量 spill），无 libc、无锁、无文件轮询，异常面最小。
9. **`/tmp_bt` 打不开时无报告**：与“ctor 未执行”在主机侧不可区分；须结合 deploy 输出的
   dlopen handle（非 0）与 maps 中 `addon_ram*.so` 映射来区分，再决定是否重试。
10. **对比 F 的改进**：`a7imscan.so` 自带 `/tmp/a7glob.bin` 回退与 `mkdir /tmp_bt`，在 A7R3A
    上 `/tmp` 是 vfat Flash——若 `/tmp_bt` 异常，F 有写 Flash 的风险。本载荷刻意 fail-closed；
    建议后续把 F 的回退逻辑按 B 收紧（属于 F 的后续工作，不在本工作范围）。
11. 本工作**没有**连接相机、没有 USB、没有部署；`.so`、解析器、文档均为本地文件。
