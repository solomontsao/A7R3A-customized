# F — A7R3A `im.elf` 只读共享对象扫描器（`a7imscan.so`）

> 状态：**本地构建 + 静态验证完成；未上机、未连接相机、未部署、未写入任何设备。**
> 目标：Sony ILCE-7RM3A，固件 1.00（build `37161_01.2021032401`），运行中的
> `im.elf` 菜单进程（lead 实测 service mode 下 PID 155，maps 中 `viewUnified2.so`
> 存在）。Jiritsu/Factory JIT 上下文里没有 `viewUnified2` 映射，因此必须把扫描器
> 作为 `dlopen` 构造函数加载进 `im.elf` 本身执行。

## 1. 产物

| 文件 | 说明 |
|---|---|
| `payloads/im/a7r3a_imscan.c` | 扫描器源码（freestanding、raw syscall、constructor） |
| `work/build/a7imscan.so` | 构建产物，大小 **8,300 B**，SHA-256 `32d5cba64e03344701001e5f4222daa7a1f02aafbbafb0224768cf1e2f732009` |
| `tools/parse_imscan_report.py` | 报告解析器（JSON / 摘要 / `--selftest`） |
| `work/r3a-inject/F-imscan.md` | 本文件 |
| `work/r3a-inject/F-imscan.json` | 机器可读规格（布局、构建事实、验证与风险） |

扫描器通过仓库既有的纯 RAM 注入链加载：
`ptrace + remote mmap2 + dlopen("/tmp_bt/addon_ram*.so")`。构造函数只读运行，
不依赖 libc，不 `unlink` 自己，加载后立即返回；报告写入 `/tmp_bt/a7glob.bin`。
注入器随后用 `busybox` 把 920 字节报告取回主机。

## 2. 构建

仓库根目录执行（与 `work/r3a-inject/F-imscan.json` 的 `build_command` 一致）：

```sh
tools/zigvenv/bin/python -m ziglang cc --target=arm-linux-gnueabi \
  -mcpu=generic -fPIC -Os -ffreestanding -fno-builtin \
  -fno-unwind-tables -fno-asynchronous-unwind-tables -nostdlib -shared \
  -Wl,--no-undefined -Wl,-z,noexecstack \
  -o work/build/a7imscan.so payloads/im/a7r3a_imscan.c
```

静态验证结果（`pyelftools` 读取产物）：

| 检查项 | 结果 |
|---|---|
| EI_CLASS / EI_DATA | `ELFCLASS32` / `ELFDATA2LSB` |
| e_type / e_machine | `ET_DYN` / `EM_ARM` (40) |
| `DT_NEEDED` | **无**（不依赖 libc/libdl/libgcc） |
| `.dynsym` 未定义符号 | **0**（dynsym 仅保留 null 符号） |
| `DT_TEXTREL` | 无 |
| 构造函数 | `.init_array` 1 项，`R_ARM_ABS32` 重定位到已导出符号 `a7imscan_ctor`（`STT_FUNC`，`0x102d4`，位于 R-X `PT_LOAD`） |
| 动态重定位 | `.rel.dyn` 仅 8 字节（1 条 `R_ARM_ABS32`，`a7imscan_ctor`） |
| `DT_RELCOUNT` | **无**（见下方加载器兼容说明） |
| `DT_FLAGS` | `BIND_NOW`（与仓库 addon 一致） |
| `PT_GNU_STACK` | flags=6（RW，**不可执行**） |
| 编译告警 | `-Wall -Wextra` 零告警 |

> 注：`.so` 用 `-g` 的调试副本仅用于验证，未作为交付物。
>
> **加载器兼容说明（重要）**：仓库 `docs/LESSONS_LEARNED.md` 2.1 记录
> A7R3 系固件 glibc 2.11.2 的 `ld.so` 在加载“BIND_NOW + `DT_RELCOUNT`”
> 的共享库时会崩溃，常规解法是 `-Wl,-z,nocombreloc`；zig 的 lld 不认这个
> 选项。这里改用源码级等价手段：把构造函数导出（`visibility("default")`、
> 非 `static`），clang/lld 就把 `.init_array` 填成对自身符号的
> `R_ARM_ABS32`，而不再产生 `R_ARM_RELATIVE`，因此 lld 不输出
> `DT_RELCOUNT`。构建命令保持任务要求原样，无需额外链接参数。符号名唯一，
> `dlopen` 时由自身符号表解析，`RTLD_LOCAL/GLOBAL` 均可。

## 3. 运行语义与安全边界

* 入口：`__attribute__((visibility("default"))) __attribute__((constructor)) void a7imscan_ctor(void)`（导出仅为规避 `DT_RELCOUNT`，见 §2 说明）；
  无参数、无返回值、无 libc 调用。构造函数完成即返回，注入器 `deploy_ram.py`
  在 `dlopen` 后 `sleep(0.8s)` 再读日志，扫描通常在几十毫秒内完成。
* **只读**：只读 `/proc/self/maps`、`/proc/self/comm` 和目标库 RW 映射；
  每次解引用前都用 maps 中的可读区间做范围校验，扫描循环只遍历已确认的
  `rw-p` 连续区间。不修改任何相机内存，不碰 Flash。
* 唯一的写入：`/tmp_bt/a7glob.bin`（tmpfs）。`/tmp_bt` 打不开时才
  `mkdir /tmp_bt` 重试，再不行退化到 `/tmp/a7glob.bin`；`status` 的
  `report_fallback_path_used` 与 `path_id` 会标记。
* **不删除自己**：不调用 `unlink`/`dlclose`。重复注入时仓库会给
  `/tmp_bt/addon_ram_N.so` 递增文件名，确保构造函数重新执行。
* 扫描预算：node 扫描最多 12 MiB，ProcMgr 扫描最多 4 MiB，指针引用扫描
  最多 24 MiB（超出置 `scan_byte_cap_hit`/`ref_scan_budget_hit` 状态位）。
  node 引用只扫前 2 个候选，ProcMgr 引用最多 4 个候选。
* `/proc/self/maps` 最多记录 512 个可读区间；`im.elf` 映射数远超此值的
  可能性很低，溢出会置 `maps_range_table_truncated`。

## 4. 报告格式（v1，920 字节，小端）

```
offset 0    header  200 B   50 x u32（其中 comm 占 16 B）
offset 200  nodes   512 B   8 x 64 B
offset 712  procs   208 B   4 x 52 B
total               920 B
```

### 4.1 header（50 个 u32）

| off | 字段 | 含义 |
|---:|---|---|
| 0 | `magic` | `0x41374953`（LE 字节 `53 49 37 41`，即 “A7IS”） |
| 4 | `version` | 1 |
| 8 | `size` | 920 |
| 12 | `status` | 错误/诊断位（见 4.4） |
| 16 | `pid` / 20 `tid` | 构造函数所在进程/线程 |
| 24 | `comm[16]` | `/proc/self/comm`（`im.elf`；NUL 补齐） |
| 40 | `flags` | 结果/存在性位（见 4.2） |
| 44 | `menu_kind` | 0=无，1=`viewUnified2.so`，2=`viewUnified7.so`（兜底） |
| 48 | `menu_base` | 选中菜单库装载基址（maps 中最低映射起点） |
| 52 | `menu_end` | 该库所有映射的最高 end |
| 56 | `menu_rw_start` / 60 `menu_rw_end` | 第一段连续 `rw-p` 映射 |
| 64 | `menu_rx_start` / 68 `menu_rx_end` | `r-xp` 映射（vtable 槽校验用） |
| 72 | `vu2_base` / 76 `vu2_end` | `viewUnified2.so` 映射范围（0=不存在） |
| 80 | `vu7_base` / 84 `vu7_end` | `viewUnified7.so` 映射范围 |
| 88 | `caution_base` | `CautionConfig.so` 基址 |
| 92 | `caution_end` | 该库最高 end |
| 96 | `caution_rw_start` / 100 `caution_rw_end` | `CautionConfig.so` RW 映射 |
| 104 | `caution_rx_start` / 108 `caution_rx_end` | `CautionConfig.so` RX 映射 |
| 112 | `libobj_base` / 116 `libobj_end` | `libObj.so` 映射范围 |
| 120 | `self_base` | 本 addon（`addon_ram*`）映射基址 |
| 124 | `imelf_base` | `im.elf` 可执行映射基址 |
| 128 | `proc_vptr_off` | 固定 `0x00867c28`（A7R3A 移植常量） |
| 132 | `proc_vptr_addr` | `menu_base + 0x00867c28`；不在模块范围内则为 0 |
| 136 | `maps_lines` | `/proc/self/maps` 行数 |
| 140 | `node_scan_bytes` / 144 `node_scan_words` | node 扫描实际覆盖量 |
| 148 | `node_vptr_hits` | vptr 落在 CautionConfig 范围的 word 数 |
| 152 | `node_count_hits` | 上述中 `count==6` 的数量 |
| 156 | `node_parent_hits` | 上述中 `parent==0` 的数量 |
| 160 | `node_plausible_hits` | 严格/次严格候选总数（tier 0/1） |
| 164 | `node_stored` | 存入报告数组的候选数（≤8） |
| 168 | `proc_vptr_hits` | 等于 `proc_vptr_addr` 的 word 数 |
| 172 | `proc_stored` | 存入报告数组的候选数（≤4） |
| 176 | `proc_refs_total` | 已存 ProcMgr 候选的指针引用总数 |
| 180 | `report_len` | 920 |
| 184 | `path_id` | 0=`/tmp_bt/a7glob.bin`，1=`/tmp/a7glob.bin` |
| 188 | `build_id` | `0x20261126` |
| 192/196 | `reserved0/1` | 0 |

### 4.2 `flags`（结果位）

| bit | 名称 | 含义 |
|---:|---|---|
| 0 | `viewUnified2_present` | maps 中存在 `viewUnified2.so` |
| 1 | `viewUnified7_present` | maps 中存在 `viewUnified7.so` |
| 2 | `CautionConfig_present` | maps 中存在 `CautionConfig.so` |
| 3 | `libObj_present` | maps 中存在 `libObj.so` |
| 4 | `im_elf_mapped` | maps 中存在 `im.elf` 可执行映射 |
| 5 | `addon_self_mapped` | maps 中存在本 addon（证明 dlopen 成功） |
| 6 | `comm_read_ok` | `comm` 已读取 |
| 7 | `relaxed_node_scan_used` | 严格规则无候选时启用了 tier-2 兜底扫描 |
| 8 | `maps_range_table_truncated` | 可读区间表超过 512 项 |
| 9 | `menu_rw_usable` | 菜单库 RW 区间可用于扫描 |
| 10 | `caution_rw_usable` | CautionConfig RW 可用 |
| 11 | `proc_vptr_target_in_module` | `base+0x867c28` 在模块范围内 |
| 12 | `node_strict_found` | 至少 1 个 tier 0/1 候选 |
| 13 | `node_relaxed_found` | 至少 1 个 tier-2 候选 |
| 14 | `proc_candidate_found` | 至少 1 个带 vtable/RTTI 佐证的 ProcMgr 候选 |
| 15 | `report_written` | 报告完整写入（最重要成功位） |

### 4.3 候选记录

**node（64 B）**：`addr, off(相对 menu_base), vptr, vptr_off(相对 caution_base),
count(+0x08), depth(+0x14), parent(+0x10), children(+0x04), props(+0x0C),
flags, tier, ref_n, refs[4]`。
`tier`：0=`strict`（count==6、parent==0、children+props 结构均合理），
1=`count6`（count==6、parent==0、children 合理），2=`relaxed`（parent==0、
2≤count≤16、children 合理；仅在 tier 0/1 为空时扫描）。
`refs[4]` 为 `ref_n` 的前 4 个地址（指向该 node 的 word 位置，全部位于菜单库 RW）。

**proc（52 B）**：`addr`（vptr 槽/对象地址）、`off`（相对 menu_base）、
`vptr`（==`menu_base+0x867c28`）、`flags`、`ref_n`、`refs[8]`。
`flags`：bit0 vtable 前两个槽为 Thumb 且指向菜单库 RX；bit1 vtable-4 的
typeinfo 名字含 `CmnViewProcessDataMgr`；bit2 存在指向该实例的指针。

### 4.4 `status`（错误/诊断位）

`0x1 maps_open_failed`、`0x2 maps_empty`、`0x4 maps_line_truncated`、
`0x8 maps_line_malformed`、`0x10 no_menu_library`、`0x20 no_caution_mapping`、
`0x40 scan_byte_cap_hit`、`0x80 ref_scan_budget_hit`、`0x100 report_open_failed`、
`0x200 report_write_failed`、`0x400 report_fsync_failed`、
`0x800 report_fallback_path_used`、`0x1000 maps_read_error`。
`status==0` 且 `flags & report_written` 才算一次完整扫描。

## 5. 解析器

```sh
# 人类可读摘要 + 完整 JSON
tools/zigvenv/bin/python tools/parse_imscan_report.py a7glob.bin

# 只输出 JSON / 写入文件
tools/zigvenv/bin/python tools/parse_imscan_report.py a7glob.bin --json
tools/zigvenv/bin/python tools/parse_imscan_report.py a7glob.bin --out a7glob.json

# 无相机时可跑的布局自检（合成报告 → 解析 → 断言）
tools/zigvenv/bin/python tools/parse_imscan_report.py --selftest
```

JSON 关键字段：`header`（ranges、proc_target、scan 计数、flags/status 位名）、
`node_candidates[]`、`proc_candidates[]`、`verdict`（`proc_mgr_found`、
`node_root_offset_candidates`、`process_is_im_elf` 等）、`problems[]`。

报告取回方式取决于 service shell 工具：任何**字节精确**的 920 B 拷贝都行
（`busybox base64` / `busybox od -An -tx1 -v` / 仓库 `sdk_show_hex` 读
`/proc/<pid>/mem` 均可；注意按小端还原字节，不要按文本行丢前导零）。

## 6. 上机预期（A7R3A，若 R3 移植常量成立）

* `comm == "im.elf"`，`flags` 含 `viewUnified2_present | CautionConfig_present | libObj_present | report_written`；
* `menu RW` 为 `viewUnified2.so` 的 `.data.rel.ro/.data/.bss` 段；
* `proc_vptr_addr == menu_base + 0x00867c28`，`proc_candidates[]` 期望 1 个，
  其 `off` 应接近 R3 的 `0x00a48b10`（guard 在 `off-4`，即 `0x00a48b0c`），
  `refs` 给出引用该实例的全局指针位置（可反推 `VU2_PROC_MGR_INST`）；
* `node_candidates[]` 中 tier 0/1 候选的 `off` 即 `VU2_MENU_ROOT_OFF` 的候选，
  若 A7R3A 与 R3 同构应接近 `0x00a51c60`；`refs` 是引用根节点的位置；
* 若 `node_strict_found` 为 0 但 `node_parent_hits > 0`，说明 count/parent
  规则命中但 children/props 判据不满足，需人工看原始字段调整判据；
* 若 `proc_vptr_hits == 0`：A7R3A 的 ProcMgr vtable 槽不是 `+0x867c28`，
  报告仍给出 `viewUnified2` 基址与全部范围，供下一轮静态定位。

## 7. 本机验证记录

1. 用给定命令构建成功，产物 `work/build/a7imscan.so`（8,300 B；
   SHA-256 见 §1）；`-Wall -Wextra` 编译零告警。
2. `pyelftools` 校验：ELF32/ARM/ET_DYN，无 `DT_NEEDED`、无未定义符号、
   无 `TEXTREL`、无 `DT_RELCOUNT`、`.init_array` 的 1 条 `R_ARM_ABS32`
   指向已导出 `a7imscan_ctor`（`0x102d4`，RX）、`GNU_STACK` 不可执行。
3. 用带 `-g` 的调试副本读取 DWARF，把 4 个结构体的 size/member offset
   与解析器常量逐项比对：**71/71 PASS**（header 200 / node 64 / proc 52 /
   report 920，nodes@200、procs@712）。
4. 解析器 `--selftest` 通过（合成报告 → JSON 断言），并验证空文件、
   短文件、全零文件的错误路径。
5. 反汇编 `a7imscan_ctor` 确认：`push` 序言后依次 `svc getpid/gettid`、
   `open/read/close /proc/self/comm`、`open /proc/self/maps`、
   `read(…, 0x200)`、报告写入等 raw syscall 序列，无 PLT/libc 调用。
6. 额外对照仓库 `LESSONS_LEARNED.md` 2.1：产物无 `DT_RELCOUNT`，
   规避 glibc 2.11.2 `BIND_NOW` 加载崩溃（详见 §2 注）。

## 8. 风险与限制

1. **偏移未上机验证**：`0x867c28` 是仓库对 A7R3A 的部分移植常量
   （R3 为 `0x867ae0`，+0x148），并非 A7R3A 实测值；node 根也没有已知
   A7R3A 偏移。扫描器把“找不到”也作为有效结果输出（逐级命中计数），
   不会因为常量错误写坏任何东西。
2. **启发式根节点判据**：`count==6 && parent==0` 来自 R3 的 6 大类菜单树；
   若 A7R3A 顶层结构不同，tier 0/1 可能为空，此时 tier-2 兜底与
   `node_vptr_hits/node_count_hits/node_parent_hits` 计数仍能定位方向。
3. **RTTI 依赖**：typeinfo 名字校验用于加分，不作为入选硬条件；
   若固件做了 RTTI 精简，候选仍会以 vtable 槽校验 + 结构判据出现。
4. **活进程竞态**：菜单进程在扫描期间可能修改/重建节点字段（只读竞态
   不会崩，但字段可能瞬时不一致）；不要在该进程正在做重初始化时注入。
   映射本身在菜单使用期间不会卸载；若极端情况下被卸载，读已映射页不
   会立刻崩，但仍属理论风险。
5. **映射连续性**：只扫描菜单库**第一段连续 `rw-p`**；若 A7R3A 的
   `viewUnified2.so` 出现 RELRO 式拆分，`.bss` 后段可能漏扫（报告会显示
   `menu_rw_*` 实际范围）。R3/A7R3A 现有库均无 `PT_GNU_RELRO`。
6. **/tmp_bt 可写性**：依赖仓库 deploy 已确认 `/tmp_bt` 为 16 MiB tmpfs 且
   可写；失败时退化 `/tmp` 并由 `path_id`/status 标注。
7. **PID 差异**：R3 的 `deploy_ram.py` 硬编码期望 PID 158；A7R3A service
   mode 实测 155，注入脚本需 `--force`/适配（不属于本扫描器）。
8. **构造耗时**：最坏情况（多候选 + 全预算引用扫描）为约 20–30 MB 读取，
   仍在注入器 0.8 s 窗口内；正常情况（无候选）只有一次 maps 解析 + 两段
   RW 线性扫描。
9. 本工作**没有**连接相机、没有 USB、没有部署；`.so` 与文档均为本地文件。
