# A7R3A Service Terminal 只读探测结果

日期：2026-11-26　相机：ILCE-7RM3A，firmware 1.00，Mass Storage → 服务模式切换后执行。
方法：在 Parallels Ubuntu VM 内通过 pmca libusb 打开 `054C:0336`，认证后
`SonySenserCamera.setTerminalEnable(True)`，用 terminal shell 执行只读命令。

## 关键结果

| 项 | 值 |
|---|---|
| `pidof im.elf` | **155** |
| `/proc/155/comm` | `im.elf` |
| `/proc/155/maps` | 42,536 B |
| `viewUnified2.so` | ✅ 已映射 |
| `libObj.so` | ✅ |
| `libc-2.11.2.so` / `libdl-2.11.2.so` | ✅ |
| `libBizFw.so` / `libInfraFsys.so` | ✅ |
| `/tmp_bt` | tmpfs，rw，**1 MiB** |
| `/usr` | ext2 ro（`/dev/nflasha15`） |

结论：**服务模式下 im.elf 就是加载了 viewUnified2 的菜单进程**，ptrace + 远程 dlopen
注入路径在 A7R3A 上具备运行上下文。先前 Factory 0x1001 JIT 看不到 viewUnified2，
是因为它跑在维护/Jiritsu 上下文。

## 与仓库 v3.10 假设的差异

- `im.elf` PID：**155**（仓库硬编码 158，需 `--force` 或改检查）
- 机型字符串 `ILCE-7RM3A` 含 `ILCE-7RM3`，仓库 model check **不会拦截**
- `libdl` dlopen `0xBB1`、dlerror `0xDED`（已入分支）
- libc SVC `0x24F78` 不变
- `/tmp_bt` 只有 1 MiB，注入的 `.so` 与 helper 必须控制在容量内

## 未做

- 未执行 ptrace/dlopen；未写 `/tmp_bt` 之外；未改 Flash；
- scanner 尚未注入；root/ProcMgr 仍未定位。

## 下一步

1. 移植/运行仓库的纯 RAM deploy 到 A7R3A（PID 155、libdl 偏移、macOS/VM USB 通路）；
2. 注入 `a7r3a_imscan.so`，报告 root/ProcMgr；
3. 填常量后编译 native tab7，纯 RAM 注入验证。
