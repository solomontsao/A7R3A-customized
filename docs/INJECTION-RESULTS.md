# A7R3A 纯 RAM 注入实测结果（benign + imscan）

日期：2026-11-26
目标：ILCE-7RM3A firmware 1.00，service mode `im.elf` PID **155**
方式：VM 内 terminal RPC + host 侧 Zig 生成 helper；全程只写 `/tmp_bt` tmpfs。

## 1. benign_probe.so

- `dlopen(/tmp_bt/addon_ram.so) -> handle=0x2cae38`
- `/tmp_bt/benign.bin` = **64 B**，magic `BENG`，解析：
  - version=1, size=64, pid=155, tid=155, counter=1, prev=0,
  - comm=`im.elf`, flags=0x0B, build_id=0x20261126。
- 证明：ptrace + remote mmap2 + mem_writer + dlopen 注入链在 A7R3A 上可用。

## 2. a7imscan.so

- `dlopen(/tmp_bt/addon_ram_2.so) -> handle=0x29d9d0`
- `/tmp_bt/a7glob.bin` = **920 B**，报告 magic `0x41374953`
- viewUnified2 base `0x15008000`，RW `0x15842000..0x15a51000`
- CautionConfig base `0x15ac0000`
- ProcMgr 目标 `base+0x867c28`，命中 **1** 个：
  - runtime `0x15a50c60`，模块偏移 **`0x00A48C60`**
  - flags: vtable_slots_plausible / rtti_cmn_view_process_data_mgr / refs
  - pointer ref `0x158dbbc8`（模块偏移 `0x008D3BC8`）
- `ProcMgr guard` 推定为 `0x00A48C5C`（word=1），inst=`0x00A48C60`（vptr 正确）。

## 3. 菜单根节点（手工内存验证）

从 `im.elf` `/proc/155/mem` 读取：

| 偏移 | 内容 |
|---|---|
| `base+0x00A51DB0` | vptr=`0x163C4958`（CautionConfig），children=`0x158E17D8`，count=**6**，props=`0x15A52C0C`，parent=**0** |
| `base+0x00A51C60`（R3 旧根） | 前 0x18 为 0；+0x18 是另一个 count=5 的节点 → **旧偏移无效** |

children 数组 6 个指针均有效（`0x15a54658/0x15a5ff90/0x15a5ca20/0x15a57a2c/0x15a548d8/0x15a57a54`）。

**结论：A7R3A 菜单根 = `0x00A51DB0`**（R3 3.10 为 `0xA51C60`，+0x150）。

## 4. 已提交常量

commit `e84954e`：

- `VU2_MENU_ROOT_OFF = 0x00A51DB0`
- `VU2_PROC_MGR_GUARD = 0x00A48C5C`
- `VU2_PROC_MGR_INST = 0x00A48C60`

## 5. 回滚/清理

- `/tmp_bt/addon_*`、`sdk_*`、`benign.bin`、`a7glob.bin` 已删除；
- 终端已关闭，service 设备已断开；
- 相机恢复 Mass Storage `054C:0D99`；
- VM 已停止；
- 未写 `/usr`/Flash；所有相机侧写入都在 tmpfs。
