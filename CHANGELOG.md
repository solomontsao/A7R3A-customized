# Changelog

## V1.80 DisplayCal · macOS App v2.4.4 — 2026-12-23

### Changed — LUT 细节默认值
- 新默认：**Level -7 / Mode Auto / V/H 0 / B/W Type1 / Limit 0 / Crispening 0 / Highlight 0**；bits **`0x00000200`**；state/copyB **`00f90000000000`**；UI 索引 `(0,0,2,0,0,0,0)`。
- B 语义不变：每次**实际切换 LUT** 重置为新默认；同 LUT 重选保留手动值；切包变 Off/重扫/关闭/install/reset 同样 reset。
- 同步 5 个默认位置：addon static + reset、weak getter stubs、kernel `fl4_abi.h` default、kernel `fl4.c` static detail。
- 新 `.ko` `bd551cf2…`（39,492 B，需冷启动）；addon `0d4d8d40…`（1,848,492 B）；probe `28051bf8…`；App 2.4.4/build10；app zip `ee2bf160…`（134,712,823 B）。
- 验收：用户确认 LUT24 默认显示 **-7/自动/0/Type1/0/0/0**；改非默认（手动/Type3/+7）切 LUT25 回新默认、切回 LUT24 仍新默认。STAT：LUT24 `bits=00000200` state=`00f90000000000`；手动 `00000210`→`01f90000000000`；Type3 `00002210`→`01f90002000000`；Level+7 `0000221e`→`01070002000000`；LUT25 回 `00000200`→`00f90000000000`。
- 注意：Mode=Auto 下的画面 A/B 未重测（旧 -7 软/+7 锐证据是 Manual）；本版验收为默认显示/落位/切换重置/CS 接管仍启用。

## V1.80 DisplayCal · macOS App v2.4.3 — 2026-12-21

### Fixed — 维护版
- `detail_reassert_fail>=16` 单向 latch：成功 `detail_apply_state` / `detail_restore_state` / `FD_DETAIL SET` 后清零，失败恢复后重新允许漂移修复；上限仍防写风暴。
- 源码 `fl4_abi.h` 的 `a7r3_lut_detail_default()` 对齐为 `{-7,1,0,2,0,0,0}`；修正源码重建哈希与 v2.4.2 发布 ko 相同（`8da261c0…`）；`fl4.c` 静态 `detail` 初值仍旧（与发布 ko 一致，运行时被 addon SET 0x2210 覆盖）。
- v2.4.2 full-source zip 已替换为修正后源码（v2.4.2 二进制不变）。
- 产物：App 2.4.3/build9、addon `56d757c3…`（不变）、ko `e0f7a6fc…`（39,492 B，需冷启动）、probe `1154ae14…`（36,288 B）；payload 不变。
- 用户真机快速验证 v2.4.3：LUT24 + Limit7 落位 `0x72210`；关闭恢复 `0x2210`/`sel=0`；`reassert_fail=0`。latch 恢复路径未人为制造 16 次失败上机验证。

## V1.80 DisplayCal · macOS App v2.4.2 — 2026-12-21

### Fixed — 自定义 LUT 下 Creative Style Sharpness 叠加（“回落到创意外观管线”）
- 用户实测：PP=关/Creative Style 下，创意风格锐度 +3 时 LUT Detail -7 仍锐；CS 调 0 后 -7 变软/+7 更锐。
- 根因：PP=关时原生锐度仍由 Creative Style Sharpness state `0x64611D5A`（+0x6E2，−3…+3）贡献；v2.4.1 只写 PP Detail state/copies，未接管 CS。另 native 0x4074 整机 apply 会重写 PP Detail state 为旧 stock（state 旧/copyB 新/`ovr=1` 过期）。
- 修复（新 `.ko`）：LUT Detail 激活时保存/清零 CS state + 活跃 snapshot B `0x6419F262`，关闭恢复 pre-LUT 基线；coord/preview/photo 热钩子回读 PP `state`+`copyB` 与 CS，漂移重写；新增 `generation`/`load_busy` 校验、A7R3A fw1.00 签名门控、读失败不写、失败上限 16、部分写回滚与 STAT 诊断。移除误清的 B+0x6E2（实测非 CS 值）。
- 验收（用户）：CS +3 下 LUT Detail -7 明显变软、+7 明显更锐、关闭 LUT 后 +3 恢复；STAT 活跃期 PP state=`01f90002000000`、CS=00、`reassert_fail=0`，关闭恢复 CS=03。v2.4.2a 与最终 v2.4.2c 均通过。

### Fixed — 冷启动后 LUT 风格列表只有 2 行
- v2.4 自动扫描只执行一次，冷启动首进 Tab7 时 SD 未就绪就把 done 置 1，页面缓存“关闭+第一项”。
- 改为最多 8 次有界重试，扫描成功（>1 项）才置完成并更新 NODE 计数；日志 `SDK_LUT_AUTOSCAN_TRY/OK/GIVEUP`。最终 v2.4.2c 冷启动首进第 3 页=60 项（用户确认）。

### Version
- App 2.4.2/build8；addon `56d757c3…`（1,848,516 B）；ko `8da261c0…`（39,420 B，需冷启动）；probe `bcd12592…`（36,216 B）；payload 不变。

## V1.80 DisplayCal · macOS App v2.4.1 — 2026-12-21

### Changed — LUT 细节默认值（B 方案）
- 默认七项改为：**Level -7 / Mode 手动 / V/H 0 / B/W Type3 / Limit 0 / Crispening 0 / 高亮细节 0**（`SDK_LUT_DETAIL=0x2210`；raw `01f90002000000`）。
- 每次**实际切换 LUT** 重置为这组默认值（A→B、B→A、关闭后再选、切包变 Off、刷新 SD LUT 清选中）；同 LUT 重选保留手动值；只打开列表/滚动/切包但当前 LUT 不变不重置。
- `a7r3_lut_select` 仅在所选全局 LUT 变化时先 reset 再 push；`a7r3_lut_install`/reset/切包清选中/重扫清选中同步 reset。
- `.ko` **不变**（仍 ABI3 `4b981e7f…`）；addon 显式发 `FD_DETAIL SET`，无需重启相机。App 2.4.1/build7；addon `dfef83d9…`（1,848,088 B）。
- 用户验收：A→B→A 每次都回 `-7/手动/0/Type3/0/0/0`；同 LUT 重选保留手动值；同一 LUT Level -7↔+7 预览锐度明显变化、两张 JPEG 明显不同。
- STAT `bits=00002210 level=-7 mode=1 vh=0 bw=2 limit=0 crisp=0 hi=0`，state/copyB=`01f90002000000`；copyA 被 av-cam 原生 writer 覆盖（baseline 亦非零），不声称三份相等；实际预览/JPEG 已由用户确认。
- 交叉审查后新增：SD LUT 刷新清选中路径重置；保持旧 ko 并回退 kernel 默认源改动（避免新 ko 未加载/需冷启动）；App 重签/清 pycache；copyA 声明收窄。

## V1.80 DisplayCal · macOS App v2.4 — 2026-12-20

### Fixed — LUT 风格列表只显示 2 项
- 根因：第 3 页原生选项列表在扫描 SD LUT 前已渲染/缓存（当时 count=1 → 关闭+第一项）；扫描后 count/名字已对但不重建，直到退出再进第 3 页。
- 修复：Tab7 首次布局前自动扫描 SD LUT 一次；进入第 3 页直接显示 60 项、按包过滤正常（用户实测）。`addon_lut.so` 重新构建 `fa458b41…`（1,847,164 B）；`.ko` 不变。

### Fixed — VM bridge 相机句柄失效自动恢复
- 20:15 报错 `VM bridge 在运行，但相机句柄已失效/相机不在 VM 中`；不是 v2.3 回归（v2.2/v2.3 的 app_inject.py 与 bridge 字节相同）。
- 根因：相机 11:45 离开 VM、20:13–20:15 重新枚举到 host `0d99`；11:37 bridge 仍缓存旧 USB 句柄，ping 持续 GenericUsbException/Timeout。
- v2.4 App「检测 VM/一键注入/卸载」加 `--recover`：按 host IP 找 Parallels VM → `prlsrvctl usb` 发现相机 → `prlctl set --device-connect`（不抢另一个 VM）→ guest `lsusb` 确认 → 安全重启 bridge listener → 等 `BRIDGE_READY` → 重 ping；最多 2 轮。轮询不自动恢复；错误后 15s 退避；Swift 清 connected/didAutoInject。
- 验收：用户原场景（host 0d99 + stale bridge）自动恢复约 5s；bridge 被 kill 场景约 19s；最终审视修订版复测 VM 0d99 stale bridge 恢复 + `--inject --recover` RC0、fl4/addon 加载正常；仅 `--recover` 才触发，poll 路径不触发。审查后补：预检脚本/监听者后才杀 bridge、无 fallback 名称、错误分型、poll/auto-inject 竞态、`A7R3_VM_NAME`。
- App v2.4（build 6），仅 App 改动；`.so/.ko` 与 v2.3 相同。新 tag `V1.80-DisplayCal-v2.4`。

## V1.80 DisplayCal · macOS App v2.3 — 2026-12-20

### Added — LUT 细节（PP Detail 移植）
- 浮窗主面板 8 行：新增中文「LUT细节」；ENTER 进入 7 行详情页（LEVEL/MODE/V/H BAL/B/W BAL/LIMIT/CRISPENING/HI DETAIL），ENTER 提交、MENU 返回/回滚。
- 原生第 7 类第 3 页末尾新增独立二级菜单「LUT细节」：第 1 页 Level/Mode/VH/BW（4 项）、第 2 页 Limit/Crispening/Highlight（3 项）。
- 新字体：新增与现有行一致的 13px 中文点阵字（LUT细节/细节等级/模式/V/H 平衡/B/W 平衡/限制/清晰化/高亮细节）+ 11px 提示；用户确认无溢出。
- ABI v3：`FD_DETAIL=0x7E61`，7 字段 4-bit 打包；内核写 av-cam PP Detail 状态 + 两个消费者拷贝；关闭 LUT 恢复原状态。
- 真机验收：匹配 A/B（仅 Level +7→-7）预览锐度明显变化；同参数两张 JPEG 明显不同；关闭 LUT 后 raw state/copies 恢复启动基线（sel=0, ovr=0）；`SDK_FAULT=0`（dmesg 仍有 1 条未定位 breakpoint debug exception）。
- 交叉审查修订：基线每次关闭后重新取样、读取失败不写、三份写全成功才算成功、STAT raw 回读、writer/packer 签名门控、ABI<3 UI 置灰、sel=0 恢复移入 publish。
- 逆向：PP Detail writer 0x63bd1d40 → state 0x64611836..3c / copies 0x64326d70+0x1be, 0x64334bb0+0x1be；YDET 确认为亮度检测，非 Detail。
- App v2.3（build 5）；新增 `.ko` 32,836 B ABI3；`.so` e7ac4700…；`.so`/`.ko` 需成对。
- 新 tag `V1.80-DisplayCal-v2.3`；v2.2/v2.1/v2.0 release 保留。

## V1.80 DisplayCal · macOS App v2.2 — 2026-12-19

### Investigated
- 用户报告「电子快门启用 + 机械快门(电子前帘开) 仍响」：实测日志 `SDK_SFX_MODE=0x2` 下无 `TRIG_STATE/TRIG/PLAY`，有 `MECH_SKIP=0x2`；用户确认关闭 SFX 仍有同样声音 → 是**机械快门本体声**，不是自定义音效误触发。
- 文档明确：`电子快门启用` 仅控制自定义音效触发；机械快门(含 EFCS)物理声只能靠相机的「静音拍摄」消除。

### Fixed / hardened（v2.2）
- 触发判定前重新读取 `SILENT_SHUTTER` 状态；任何非 2 值都清除旧 ON（不再保留陈旧状态）。
- 轮询 500→100ms；切换 SFX 模式立即刷新；hook 快照 mode/es 供 worker 使用。
- 增加 EFCS 独立诊断 `SDK_SFX_EFCS_VAL`（`0x0107086e`）与 `SDK_SFX_TRIG_STATE`、`ESHUT_RAW/RC`。
- v2.2 干净单实例验收：A/B/C 模式自定义音正常；机械+EFCS 的电子快门模式无自定义 trig；0 fault。
- macOS App 2.2（build 4）；`addon_lut.so` 更新为 `e951e439…f662`（1,797,664 B）。
- 新 tag `V1.80-DisplayCal-v2.2`；v2.1/v2.0 release 保留。

## V1.80 DisplayCal · macOS App v2.1 — 2026-12-18

### Fixed
- **「SD 卡 LUT 包」点击无反应/打不开**：延迟 SD 扫描后，刚注入时 `g_pack_num=0`，`NODE_LUT_PACK` 只把 count 设为 1 而没有自动扫描；现在打开「SD 卡 LUT 包」时若 `a7r3_lut_count() <= 1` 会先自动 `a7r3_lut_rescan_sd_sync()`，再显示 包列表。
- 扫描失败路径把 `g_pack_sel` 归 0，避免残留包索引。
- v2.1 日志确认：直接点「SD 卡 LUT 包」即自动加载 6 包/60 looks（`SDK_LUT_LOADED=0x3ce24b9a`、`SDK_LUT_PACKNUM=0x6`、0 fault）；用户确认列表/选择正常。

### Changed
- macOS App 版本 `2.0 → 2.1`（build `2 → 3`）；安装包改为 `A7R3A-ExpandedMenu-macOS-v2.1.zip`；新 tag `V1.80-DisplayCal-v2.1`，v2.0 release 保留。
- 最终 `addon_lut.so` 更新为 `f20c2c2f…cedd1`（1,796,456 B）；`a7r3_fl4_r3a.ko` / `dual_hud_payload.bin` 不变。

## V1.80 DisplayCal — 2026-12-18

首个在 A7R3A 上完成 **屏幕校色 + 水平仪/直方图同显 + LUT + SFX + 画幅遮罩 + BULB14/STAPLE** 的拓展菜单完整版。
基于上游 `1219864497a-tech/A7R3A-expanded-menu` V1.80（`f026721`）。

### Added
- **屏幕校色**（第 3 页，2 页 8 行）：6 预置配方 + 5 参数（-30..+30） + 恢复默认；VPH CCM A + 3×33 LUT；LCD↔EVF 自动重施。
- **双显修复**：A7R3A 直方图 WID `0xd9d2f364`；A7R3A UXC 生成的 2380B payload 内嵌 fallback + runtime 载荷。
- **macOS App**：`A7R3A 拓展菜单注入器.app` v2.0；一键加载 fl4 ko、上传双显载荷、注入完整菜单；内置 VM-Bridge。
- 完整源码树 `expanded-menu/`、App 源码 `macos-app/`、全功能 `dist/` 与验收证据。

### Fixed
- 校色全零黄绿：CCM 11-bit 位序、word4 越界 UB、LUT 第 33 点；加入全零 stock passthrough。
- 校色 target==stock 时持续重写/日志风暴；worker/menu 竞态；主循环重复 tick。
- VFP `softfp` 导致 SIGILL → soft-float + compiler_rt。
- LUT 刷新卡死：Fsys 设备锁泄漏；改为 mount-mask 扫描（A/B）并所有路径 unlock；启动扫描延迟。
- SFX 缺失 6 个 ObjSystemSound vtable offsets。
- 画幅遮罩 8 个 grid offsets + setSize Thumb 位 + 恢复二级菜单。
- 清理路径无条件恢复；双显 route 槽位不匹配时 takeover。
- App 注入瞬态错误自动重试（最多 3 次）与 dlopen 假阴性确认。

### Verified on ILCE-7RM3A fw 1.00
- clean boot 0 fault；App 一键注入。
- 校色：全零=关闭、Apple P3、LCD↔EVF 重施、关闭恢复。
- LUT：6 包/60 looks、选包生效、关闭恢复、重复刷新。
- 双显：用户确认水平仪与直方图同屏；`SDK_DUAL_PARSE/GATE1/ROUTE` 命中。
- SFX 内置试听有声；画幅遮罩 4:3；BULB14 开关；STAPLE 跟踪 + hits=0xd26。

### Not fully verified
- SFX SD WAV（本次 SD 扫描为 0 条）。
- 遮罩 1:1/2.35:1 与三种样式。
- BULB14 实际 14-bit RAW 文件。
- 继承 V1.80 的 EV 屏蔽/回放焦点/波形/5GHz/UI60/手势/LUT 浮窗未逐项复测。
- 其它机身/固件、跨机身校色基线。

## legacy-md3 — 2026-12-01
旧 MD3/原生第7页研究快照；见 `legacy-md3/`。
