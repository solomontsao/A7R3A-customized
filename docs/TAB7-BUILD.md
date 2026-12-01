# A7R3A native tab7 编译与注入尝试

## 编译

源：`src/demo_a7r3a_tab7.c`（仅 native tab7，不启用 fb/input/touch 模块）
工具：Zig `python -m ziglang cc --target=arm-linux-gnueabi -mcpu=cortex_a9 -mfloat-abi=soft`
固件库：A7R3 v3.10 `nflasha7_unpacked/lib`（libc/libdl/libpthread）

产物：`build/demo_a7r3a_tab7.so`
- 大小 310,816 B
- SHA-256 `7ec5b8f72d972f39749320199fffba7f0caee88b92f6ef5b8e01fd0132c030ab`
- ELF32 ARM ET_DYN
- `DT_NEEDED`: libc.so.6 / libdl.so.2 / libpthread.so.0
- 无 `DT_RELCOUNT`
- 无 NEON（`v*` 指令 0）
- 唯一 undefined：`pthread_create`（weak，运行期由 libpthread 解析）

## 已填常量

commit `e84954e` + 之前：
- `VU2_MENU_ROOT_OFF = 0x00A51DB0`
- `VU2_PROC_MGR_GUARD/INST = 0x00A48C5C/0x00A48C60`
- PAS/MLT、libObj、libdl 偏移沿用已交叉验证值。

## 注入尝试

通过 host RPC + VM bridge 尝试注入：
- 已修复 bridge 的 `writeFile` 走 PMCA file transfer（避免 terminal 逐字节上传超时）；
- 但 VM/GUI USB 切换在多次重试后不稳定（服务模式复位、GUI 自动化挂起）；
- 本轮 tab7 `.so` **未 dlopen**，菜单未改动，没有写入 `/tmp_bt` 之外的任何位置。

## 下一步

1. 在 USB 状态稳定时重跑 bridge + `r3a_host_deploy.py --so build/demo_a7r3a_tab7.so`；
2. 读取 `/tmp_bt/addon.log`，确认 `SDK_A7R3A_TAB7_INSTALLED=1`；
3. 若 install 返回 -2/-4/-5，按日志的 `SDK_TAB7_BAD_ROOT/MGR_ERR/MLT_MISMATCH` 修正；
4. 验证后用 `addon_quit` 还原，再清 `/tmp_bt`。

---

## 注入验证成功（2026-11-26 22:4x）

通过 host RPC + VM bridge 实际注入：

- `dlopen(/tmp_bt/addon_ram.so) -> handle=0x2e8b50`
- `/tmp_bt/addon.log`（已保存 [tab7-addon.log](tab7-addon.log)）：

```
SDK_A7R3A_TAB7_ALIVE
SDK_TAB7_BG_SZ=0x690042
SDK_TAB7_FG_SZ=0x690042
SDK_TAB7_REF_SZ=0x5b0042
SDK_TAB7_TEXT_HOOK=0x1
SDK_TAB7_MGR_HOOK=0x1
SDK_TAB7_MLT_HOOK=0x1
SDK_TAB7_INSTALLED=0x1
```

- 写入 `/tmp_bt/addon_quit` 后：

```
SDK_TAB7_RESTORED=0x1
SDK_A7R3A_TAB7_QUIT
```

结论：root、ProcMgr、PAS/MLT、libObj TextSprite 钩子全部安装成功，且能干净还原；
没有出现 `BAD_ROOT/MGR_ERR/MLT_MISMATCH`。菜单 UI 的实际视觉确认尚未做（无法从终端截图）。

## 清理

- 删除 `/tmp_bt/addon*`、`sdk*`、日志、gate；
- 终端关闭，相机恢复 Mass Storage；
- VM 停止；未写 Flash。
