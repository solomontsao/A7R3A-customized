# 相对上游 V1.80 的本地改动

上游基线：`1219864497a-tech/A7R3A-expanded-menu` V1.80，commit `f026721553eaf3b7159a0389c43afd885fa220d2`。  
本仓库的完整源码树在 `expanded-menu/`，其 git 历史（浅克隆的本地提交）不是本仓库的历史；以下列出差异要点。

## 本地 commit 摘要（上游 f026721 之上）

1. **`64d4b3c` 屏幕校色集成**
   - 新增 `local/modules/a7r3_display_cal.c/.h`、`a7r3_display_cal_data.h`；
   - 第 7 类第 3 页新增「屏幕校色」二级菜单（2 页 8 行）；
   - 新 PROC_ID 0x7f2f..0x7f37、合成文本 0x7f010200..；
   - 挂到 entry install/tick/remove。

2. **`cdd5f49` SFX / 遮罩 / 校色修复**
   - SFX 6 个 ObjSystemSound offset 补齐；
   - 画幅遮罩 8 个 grid offset 补齐、`VU2_PAS_GRID_SET_SIZE` Thumb 位修正（0x5447DD）；
   - 恢复画幅遮罩子菜单（第 2 页第 6 行）、`want_grid` 默认安装、清理路径无条件；
   - CCM 高 11 位打包、word4 越界、LUT 第 33 点、全零 passthrough、target==stock 写风暴、worker/menu 锁；
   - build.ps1 display_cal 进入公共源，链接 `libcompiler_rt_pic.a`。

3. **`92c3c58` 延迟 LUT 启动扫描**
   - `a7r3_lut_install` 不再在 worker 内扫 SD；菜单提供「刷新 SD 卡 LUT 包」显式触发。

4. **`fdef8f1` LUT Fsys 设备锁泄漏**
   - `acquire_drive` get_drv 成功后立即取 mutex；所有拒绝路径 unlock；
   - 按 mount mask（0x3 = A/B）扫描并包含 A（SD 通过 A 的 `pf_main='E'` 路径映射）；
   - 读 `fs_type=drv+0x920`、`state=*(drv+0x135c)&0x140`；增加 `SDK_LUT_DRV/MUT/ACQ/SKIP_*/TRY_RET` 日志。

5. **`8fffa47` 双显修复**
   - `WID_HISTOGRAM` 从 R3 的 `0xc96d8ddc` 改为 A7R3A 已验证的 **`0xd9d2f364`**；
   - 新增 `local/modules/a7r3_dual_hud_payload.local.h`（A7R3A UXC 生成的 2380B fallback）；
   - `a7r3_dual_hud.c` 支持 runtime payload，缺文件时用内嵌 fallback；
   - 增加 `SDK_DUAL_PARSE/GATE1/ROUTE`（entry 1Hz）与 `SDK_DUAL_MODE`；
   - route-mismatch 时记录并 takeover（恢复旧 A7R3A 代码的兼容行为）。

6. **`1af53d3` v2.1 SD LUT 包自动扫描**
   - `tab7_popup_open_hook` 的 `NODE_LUT_PACK` 分支：若 `a7r3_lut_count() <= 1`，先 `a7r3_lut_rescan_sd_sync()` + `format_lut_scan_strings()`，再同步包数量与 LUT 风格节点数量。
   - `a7r3_lut.c` 的 `!found` 失败路径：`g_pack_sel` 超范围时归 0，避免残留索引。

7. **`b450391` v2.3 LUT Detail / PP Detail 移植（ABI v3）**
   - 新增浮窗 8 行 LUT细节 + 7 行详情页、原生第3页独立 LUT细节 子菜单（4+3 页）、中文点阵字。
   - FL4 ABI 3：FD_DETAIL 0x7E61；写 av-cam Detail 状态 0x64611836..3c + 两个消费者拷贝；sel=0 恢复。
   - 真机：Level A/B 预览/JPEG 生效、关闭恢复、0 fault。
8. **`dd3f3e6` v2.2 SFX 状态判定加固**
   - `refresh_eshutter_state` 永远按 `raw==2` 归类，非 2（含失败读取）清旧状态；解析 hook 触发前重读。
   - 100ms 轮询、模式切换立即刷新、hook 快照 mode/es 给 worker。
   - 增加 `SDK_SFX_ESHUT_RAW/RC`、`SDK_SFX_EFCS_VAL`（独立 EFCS Backup ID `0x0107086e`，仅诊断）与 `SDK_SFX_TRIG_STATE`。
   - 调查结论：v2.2 下未复现自定义音误触发；用户确认听到的是机械快门本体声（不可由 SFX 消除）；无 v2.1 修前同场景日志。

9. **`host/gen_dual_hud_payload.py`**
   - 默认输出改为 `local/modules/a7r3_dual_hud_payload.local.h`；
   - `--header` 改为输出 raw fallback 数组（避免与 runtime `g_dual_level_rec` 重定义冲突）。






## v2.4.4 — LUT 细节默认值更新（2026-12-23）

- `local/modules/a7r3_lut.c`：static 初值/reset → Level -7 / Mode Auto / VH0 / BW Type1 / Limit0 / Crisp0 / Hi0（bits `0x200`，raw `00f90000000000`）；B 语义 call sites 未变。
- `local/a7r3a_stubs.c`：weak getter 默认索引 level 0 / bw0 / limit0。
- `kmod/fl4/fl4.c` static `detail` 与 `fl4_abi.h` default → `{-7,0,0,0,0,0,0}`。
- 产物：App 2.4.4/build10；addon `0d4d8d40…`（1,848,492 B）；ko `bd551cf2…`（39,492 B，需冷启动）；probe `28051bf8…`（36,288 B）；payload 不变。证据 `v244-*`。

## v2.4.3 — 维护（2026-12-21）

- `fl4.c`：成功 apply/restore/FD_DETAIL SET 后清零 `detail_reassert_fail`，修 16 次失败单向 latch。
- `fl4_abi.h`：`a7r3_lut_detail_default` 对齐 `{-7,1,0,2,0,0,0}`；修正源码重建哈希 = v2.4.2 ko `8da261c0…`。
- 产物：App 2.4.3/build9；addon 不变 `56d757c3…`；ko `e0f7a6fc…`（39,492 B，需冷启动）；probe `1154ae14…`（36,288 B）。

## v2.4.2 — Creative Style Sharpness 接管 / PP Detail 漂移重写 / 冷启动 LUT 列表重试（2026-12-21）

- `kmod/fl4/fl4.c`：保存/清零/恢复 CS Sharpness state `0x64611D5A` + snapshot B `0x6419F262`；热钩子 `detail_reassert` 回读 PP state/copyB 与 CS，漂移重写，带 generation/load_busy、签名门控、失败上限 16、部分写回滚；不碰 B+0x6E2，不声称 COPY_A。
- `local/modules/a7r3_native_tab7.c`：自动扫描最多 8 次有界重试，`cnt>1` 才 done + 更新 NODE 计数；修冷启动 2 行列表。
- 产物：App 2.4.2/build8；addon `56d757c3…`（1,848,516 B）；ko `8da261c0…`（39,420 B，需冷启动）；probe `bcd12592…`（36,216 B）；payload 不变。证据 `v242-*`。

## v2.4.1 — LUT 细节默认值与 B 方案切换重置（2026-12-21）

- shallow commit `9ad8294`：`a7r3_lut.c` static 默认为 Level -7(索引0)/Mode Manual(1)/VH0(2)/Type3(2)/Limit 0/Crisp 0/Hi 0；`a7r3_lut_detail_reset()` 同步。
- `a7r3_lut_select()` 仅在全局选中 LUT 实际改变（`g != g_selected_idx`）时 reset；同 LUT 重选保留手动值。`a7r3_lut_set_pack` 清选中、`a7r3_lut_rescan_sd_sync` 清选中、`a7r3_lut_reset`、`a7r3_lut_install` 也 reset。
- `.ko` 未改（ABI3 `4b981e7f…`）；未改 kernel default（回退试验性改动，避免需重启且未实测新 ko）；addon 在 install/每次切换显式发 `FD_DETAIL SET`。
- App 2.4.1 / build 7；addon `dfef83d9…`（1,848,088 B）；证据 `v241-*`。copyA 被 av-cam 原生 writer 覆盖，只声称 state/copyB 回读；预览/JPEG 由用户确认。

## v2.4 修复（App + .so）

- **LUT 风格列表**（`a476f41`）：`tab7_mlt_update_hook` 在 Tab7 首次布局前自动扫一次 SD LUT，修掉“扫描前页面缓存 2 项”；用户实测直接显示 60 项、按包过滤正常。
- **自动恢复相机句柄失效**（macOS App）：手动「检测 VM/注入/卸载」加 `--recover`；Parallels VM/相机枚举 → guest lsusb → 预检 listener/脚本/python 后才重启 bridge → ping；最多 2 轮；poll 不带；错误分 `connect`/`operation`；`A7R3_VM_NAME`。
- 产物：App v2.4/build6；`addon_lut.so` `fa458b41…`（1,847,164 B，含 LUT 风格修复）；`.ko` 与 v2.3 相同。

## 未改动/未完成的已知项

- `build.ps1` 仍要求 P5 目录（上游问题）；本版 `.so` 基于现有 full build/src 与 local overrides 构建，**不保证从干净 clone 一条命令复现**。详见 `docs/BUILD.md`。
- 上游 README/docs 对 V1.80 的菜单行数、屏幕校色、画幅遮罩、`.zplook` 等多处已过期；本仓库新文档为准。
- SFX SD WAV、BULB14 实际 14-bit 文件、遮罩其它比例/样式、Fn 触摸/手势、5GHz 吞吐等未逐项终验。
