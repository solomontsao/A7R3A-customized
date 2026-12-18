# 水平仪与直方图同显（Dual HUD）修复记录

日期：2026-12-18

## 症状

此前完整版日志中：
```
SDK_DUAL_NO_PAYLOAD_BIN
SDK_DUAL_HOOKS=0x1
```
双显菜单项灰色/透传，水平仪模式只有水平仪。

## 两个独立根因

1. **直方图 WID 用了 R3 的值**
   - 新 `local/modules/a7r3_dual_hud.c` 定义 `WID_HISTOGRAM 0xc96d8ddc`（A7R3 v3.10）。
   - A7R3A 历史实验（`legacy-md3/docs/DUAL-HUD-PORT.md`）证明实际为 **`0xd9d2f364`**。
   - 其他 ID/偏移均已是 A7R3A 值（`WID_NEW_MASTER 0xd1153927`、`WID_ROOT_MASTER 0x984516c0`、全部 GOT/vtable offsets）。
2. **缺少 2380B runtime payload**
   - `a7r3_dual_hud.c` 只从 `/tmp_bt/dual_hud_payload.bin` 读取；部署未上传时 `dual_load_runtime_payload()` 返回 0。
   - A7R3A UXC：`a7r3/work/readonly/a7r3a-viewStlrec.uxc`，sha256 `84f165e0…f427e`；slot 0x29/0x2a 指纹通过。
   - 生成 payload 2380 B，sha256 `bc3c2a74…f070`，FNV-1a32 `0x03ea05d8`；与旧 A7R3A 头文件、旧 final .so 内嵌字节一致。
   - runtime bin 2392 B，sha256 `9f3218d5…c4bc1`。

## 修改

- `WID_HISTOGRAM → 0xd9d2f364`。
- 新增 `local/modules/a7r3_dual_hud_payload.local.h`（raw array fallback），
  当 `/tmp_bt/dual_hud_payload.bin` 缺失时使用；日志 `SDK_DUAL_PAYLOAD_EMBED`（本次 runtime 文件存在，走 `SDK_DUAL_PAYLOAD_OK=1`）。
- `host/gen_dual_hud_payload.py` 默认输出到 `local/modules/...`，`--header` 输出 raw fallback 数组。
- `a7r3a_entry.c` 1Hz 遥测增加 `SDK_DUAL_PARSE/GATE1/ROUTE`；`dual_get_layout_mode_hook` 增加 `SDK_DUAL_MODE`。
- route slot 不匹配时改为记录 + takeover（与旧 A7R3A 代码兼容；干净启动 slot 匹配）。

## 验收

- 用户：第7类→第1页→第2行「水平仪与直方图同显」开启 → 退出菜单 → DISP 电子水平仪档 → **水平仪与直方图同屏**；关闭。
- 日志：
  ```
  SDK_DUAL_PAYLOAD_OK=0x1
  SDK_DUAL_HOOKS=0x1
  SDK_DUAL_HUD=0x1
  SDK_DUAL_MODE=0x4
  SDK_DUAL_PARSE=0x2
  SDK_DUAL_GATE1=0x2
  SDK_DUAL_ROUTE=0x1
  ```
- 无 `SDK_DUAL_ROUTE_MISMATCH`，无 `SDK_FAULT`。
- 证据：`tests/evidence/addon-dualhud-final.log.gz`。
