# A7R3A 拓展菜单注入器（macOS App v2.4.4）

适用：Sony ILCE-7RM3A（A7R3A），固件 fw 1.00 / build 37161_01.2021032401。
纯 RAM：不写 Flash / Backup；相机断电后全部恢复。

## 前置条件

- macOS 15 或更新，Apple Silicon（当前构建为 arm64）。
- Parallels Desktop 或 UTM 的 Linux VM，相机 USB 直通给 Linux VM（`lsusb` 要看到 Sony `054c:0d99` 或 `054c:0336`）。
- VM 里已安装 `python3-usb`、`python3-pycryptodome`。
- 将 App 内 `Contents/Resources/VM-Bridge/` 目录拷入 VM（例如 `/tmp/vmbridge`）并运行：

```bash
cd /tmp/vmbridge
/usr/bin/python3 -u r3a_rpc_bridge.py
```

看到 `BRIDGE_READY` 后保持终端运行。

## 使用

1. 打开「A7R3A Expanded Menu.app」。
2. VM 地址默认 `10.211.55.5:9999`；点击「检测 VM」→ `im.elf PID = 155`。
3. 点击「一键注入拓展菜单」（检测到相机会自动注入）。
4. App 自动完成：
   - 上传并 insmod `a7r3_fl4_r3a.ko`（LUT / BULB14 / STAPLE 的内核模块）；
   - 上传双显载荷 `dual_hud_payload.bin`；
   - 上传并 dlopen 完整拓展菜单 `A7R3A-expanded-menu.so`。
5. 相机上打开：**MENU → 第 7 类 → 拓展菜单**。
   - 第 1 页：水平仪与直方图同显、画幅焦点/波形、UI 60fps、B门 14-bit RAW 等。
   - 第 2 页：快门音效、STAPLE、5GHz WiFi、遮罩、恢复默认、版本。
   - 第 3 页：LUT 参数/包/风格/刷新、屏幕校色。
6. LUT 需要 SD 卡 `LUT/` 或 `ZVC/` 里的 `.bin` / `.zplook`。刚注入后列表为空，直接点「SD 卡 LUT 包」会自动扫描并弹出包列表；也可先点「刷新 SD 卡 LUT 包」。
7. 双显：第 1 页第 2 行开启后，退出菜单按 DISP 切到电子水平仪档，应同时出现水平仪+直方图。
8. 屏幕校色：第 3 页 → 屏幕校色 → 「启用屏幕校色」；预设/参数在 2 页中。
9. LUT 细节：第 3 页末尾 → LUT细节（第 1 页 4 项，翻到第 2 页 3 项）；或长按 Fn 开 LUT 浮窗 → 第 8 行「LUT细节」。详见下方说明。

## 卸载 / 恢复

- App 内点「卸载模块」：恢复本次注入的 hooks（fl4 内核模块需重启清除）。
- 完全恢复：拔电池 10 秒 / 重启相机。
- 不要尝试 `rmmod a7r3_fl4`；该模块无卸载函数，断电即可清除。

## 注意

- App 为 ad-hoc 签名（未做 Apple 公证）。首次打开若被 Gatekeeper 拦，请右键→打开，或：
  `xattr -dr com.apple.quarantine "/Applications/A7R3A Expanded Menu.app"`。
- 仅支持 A7R3A fw 1.00；其他机型/固件请不要注入。
- 校色、LUT、BULB14、STAPLE、遮罩等只存在当前 RAM 会话。
- 更多技术来源、真机验收记录和限制：见项目 GitHub 仓库 `solomontsao/A7R3A-customized`。
- 本项目为个人研究用途，不包含 Sony 固件或固件派生库；整体 GPL-3.0。

## 快门音效说明（v2.2）

- 「快门自定义音效」的「电子快门启用」只控制**自定义音效**是否触发；使用机械快门（包括开启电子前帘）时，相机本身的机械快门声仍然存在。
- 要完全静音，请使用相机的「静音拍摄 / 电子快门」。
- v2.2 加固了快门状态读取：每次触发前重新读取静音拍摄状态、未知值不再保留旧状态、100ms 轮询、触发结果快照；并记录 `SDK_SFX_EFCS_VAL` 等诊断日志。

## v2.4：检测 VM 自动恢复（相机句柄失效）

**现象（2026-12-20 20:15 报错）**：`VM bridge 在运行，但相机句柄已失效/相机不在 VM 中`。  
**根因**：不是 v2.3 功能回归（v2.2 与 v2.3 的 App/Bridge 代码完全相同）。相机在 11:45 离开 VM、20:13–20:15 重新枚举到 macOS host `054c:0d99`；11:37 启动的 bridge 仍缓存旧 USB 句柄，ping 一直失败，必须重启 bridge。20:21 手动 attach + 重启 bridge 后，同一份 v2.3 立即恢复。

v2.4 改动（只改 macOS App；`.so` / `.ko` 与 v2.3 相同）：

- 「检测 VM」「一键注入」「卸载模块」遇到 GenericUsb/Timeout/连接失败时，自动尝试一次有界恢复（最多 2 轮，通常 5–20 秒（异常时可能更久））：
  1. 用 `prlctl list -i -j` 按 VM 地址匹配运行中的 Parallels VM（也支持 `A7R3_VM_NAME`；旧拼写 `A7R3A_VM_NAME` 也兼容）；
  2. 若 guest `lsusb` 没有 Sony：用 `prlsrvctl usb list -j` 找当前 host 的 Sony 相机，`prlctl set <VM> --device-connect <相机名>` 接到该 VM；若相机在别的 VM 则中止，不抢占；
  3. 确认 guest `lsusb` 看到 `054c` 后再重启 bridge（只杀 9999 上确实是 `r3a_rpc_bridge.py` 的 listener；不会 `pkill` 整个进程组）；
  4. 等待 `BRIDGE_READY` 并重新 ping；只有 ping 成功后才继续注入（不会提前 insmod/写文件）。
- 3 秒自动轮询不带恢复，不会反复 attach/重启；错误后轮询退避 15 秒。出错时会清 `connected` 状态并复位自动注入标记；手动点「检测 VM」即可自动恢复，恢复成功后照常自动注入。
- 实测：相机在 host `0d99` + stale bridge → 点检测 → 自动 attach → 重启 bridge → `im.elf PID=155`，约 5 秒；camera 在 VM 但 bridge 被杀 → 2 轮恢复约 19 秒；正常连接不受影响。
- 若自动恢复失败：按旧消息手动检查/attach 相机并重启 bridge；错误日志会带原始错误。Parallels 的 `prlctl` 需要在 `/usr/local/bin`；UTM/非 Parallels 环境仍按手动步骤。VM 里的 `VM-Bridge/r3a_rpc_bridge.py` 无需更换（v2.3 与 v2.4 相同）；只有 VM 的 `/tmp/vmbridge` 丢失时才需重新拷贝。
- 手动兜底：
  - 相机接回 Linux VM：Parallels 菜单「设备 → USB 与蓝牙 → ILCE-7RM3A → Ubuntu 24.04 ARM64」，或终端：
    `prlctl set "Ubuntu 24.04 ARM64" --device-connect "ILCE-7RM3A"`
  - VM 中：`fuser -k 9999/tcp; cd /tmp/vmbridge && /usr/bin/python3 -u r3a_rpc_bridge.py`
  - 等待 bridge 启动并 ping 成功后点「检测 VM」。

## v2.4.4 LUT 细节默认值更新（2026-12-23）

- 新默认七项：**细节等级 -7 / 模式 自动 Auto / V/H 平衡 0 / B/W 平衡 Type1 / 限制 0 / Crispening 0 / 高亮细节 0**。
  - 打包 bits：**`0x00000200`**；state/copyB 7B（Mode,Level,VH,BW,Limit,Crisp,Hi）：**`00 f9 00 00 00 00 00`**；UI 索引 `(level0, mode0, vh2, bw0, limit0, crisp0, hi0)`。
  - 旧默认 `0x00002210`（手动/Type3）废止。
- **B 语义不变**：每次**实际切换 LUT** 都重置为新默认（A→B、B→A、关闭后再选、切包变 Off、刷新 SD LUT 清选中、install/reset-all）；选当前同一个 LUT 再次确认不算切换，保留手动值。
- 改动：`a7r3_lut.c` static 初值 + `a7r3_lut_detail_reset()`；`fl4_abi.h` `a7r3_lut_detail_default()`；`fl4.c` 静态 `detail` 初值；`a7r3a_stubs.c` weak getter 默认索引；重新构建 `.so` 与 `.ko`。CS Sharpness 接管/PP Detail 漂移重写/自动扫描重试/latch 清零逻辑沿用 v2.4.2/v2.4.3。
- 验收：用户确认 LUT24 首次显示 **-7/自动/0/Type1/0/0/0**；改成 Mode 手动 / B/W Type3 / Level +7 后切到 LUT25 全部回新默认，切回 LUT24 仍为新默认。STAT：LUT24 `bits=00000200` → `state=copyA=copyB=00f90000000000`（`ovr=1`）；Mode 手动 `00000210`→`01f90000000000`；B/W Type3 `00002210`→`01f90002000000`；Level+7 `0000221e`→`01070002000000`；切 LUT25 回 `00000200`→`00f90000000000`。
- 注意：本轮只验证**默认值/落位/切换重置/CS 接管仍启用**；**Mode=Auto 下的画面语义与旧版 Level/CS A/B（当时 Mode=Manual）不能直接等同**，若要重新确认 Auto 下效果请另做 A/B。
- 新 `.ko`（`bd551cf2…`，39,492 B）需冷启动；App 2.4.4/build10；addon `0d4d8d40…`（1,848,492 B）；probe `28051bf8…`（36,288 B）。

## v2.4.3 维护修复（2026-12-21）

- **`detail_reassert_fail>=16` 单向 latch**：v2.4.2 中热钩子连续失败达到 16 后永久停止漂移修复，只有重启/重载才能恢复。v2.4.3 在**成功的 detail_apply_state / detail_restore_state / FD_DETAIL SET** 后清零该计数，允许失败恢复后重新启用漂移修复；状态/ABI 与 v2.4.2 相同。
- **源码默认值对齐**：`fl4_abi.h` 的 `a7r3_lut_detail_default()` 改为 `{-7,1,0,2,0,0,0}`，与 v2.4.2 发布 ko 中 RESET 分支一致；修正后从源码重建得到与 v2.4.2 ko **相同的 SHA-256 `8da261c0…`**（v2.4.3 因 latch 修复而 ko 为 `e0f7a6fc…`）。
- v2.4.3 的 `.ko` 需冷启动加载；addon 与 v2.4.2 相同（`56d757c3…`）；App 2.4.3/build9。v2.4.2 的 full-source zip 已替换为修正后的源码（运行二进制不变）。

## LUT 细节 × Creative Style Sharpness 接管（v2.4.2）

- 现象：v2.4.1 在 PP=关（Creative Style）下使用 LUT 时，**Creative Style 锐利度仍叠加**在 LUT Detail 之上：把创意风格锐度调 +3 后，即使 LUT Detail Level=-7，照片仍很锐（“回落到创意风格管线”）。
- 根因：PP=关时原生照片锐度由 Creative Style Sharpness（state `0x64611D5A` = base+0x6E2，−3…+3）贡献；v2.4.1 只写 PP Detail（`0x64611836..3C`）和两份拷贝，没有接管它。另：native 0x4074 整机设置 apply 会在切换/设 PP 时重写 PP Detail state 为旧默认（`state` 回旧、`copyB` 还新），`ovr=1` 变成过期标志。
- v2.4.2（`.ko` 更新，需重启相机加载）：
  - LUT Detail 激活时保存 Creative Style Sharpness state 与活跃 snapshot B（`0x6419F262` = `0x6419F150+0x112`，packer `0x63B72818` 实际读取）基线，**清零**；LUT 关闭/选关闭时恢复进入 LUT 前的基线。激活期间手动改 Creative Style 锐度会被覆盖并在关闭时回到 pre-LUT 基线（override 语义）。
  - 在 coord / preview gamma / photo gamma 热钩子中回读 PP Detail state、copyB 与 CS state/快照；发现漂移（如 0x4074 重写）就重新 apply；有 generation/load_busy 校验、失败计数上限 16、签名门控与 STAT 回读（`cs raw ... saved ... reasserts ... reassert_fail`）。
  - 不触碰 B+0x6E2（实测不是 CS 值，曾误清后独立变 `0xf0`）；不声称 COPY_A 相等（co-tenant writer 0x6387DAE4 会覆盖）。
  - LUT 切换 B 语义保持不变；默认值已在 **v2.4.4** 更新为 -7/自动/0/Type1/0/0/0（本段为 v2.4.2 历史）。
- 验证：用户确认 CS +3 下 LUT Detail -7 明显变软、+7 明显更锐、关闭 LUT 后 CS +3 恢复；STAT 活跃期 `state=01f90002000000`、CS `state=00`、`active=1 saved=1`、reassert 有界且无失败；关闭后恢复 CS 基线 `03`。完整数值见 `tests/evidence/v242-*` 与 `docs/VERIFICATION.md`。

## 冷启动 LUT 风格列表只有 2 行（v2.4.2 修复）

- v2.4 的自动扫描只执行一次；冷启动后第一次进 Tab7 时 SD 尚未就绪会返回空目录，却把 `done=1`，第 3 页缓存“关闭+第一项”直到退出重进/手动刷新（用户 v2.4.2 测试复现）。
- v2.4.2：`tab7_mlt_update_hook` 的自动扫描改为有界重试（最多 8 次 MLT update）；只有扫描到 >1 项才置完成并更新 NODE 计数，失败不永久 latch。日志 `SDK_LUT_AUTOSCAN_TRY/OK/GIVEUP`。
- 用户验收：v2.4.2c 冷启动后首次进第 7 类第 3 页直接 60 项；随后 LUT 切换/默认值/CS 测试正常。

## LUT 细节默认值（v2.4.1，B 方案；v2.4.4 已更新为 -7/自动/0/Type1/0/0/0）

- 默认七项：**细节等级 -7 / 模式 手动 / V/H 平衡 0 / B/W 平衡 Type3 / 限制 0 / Crispening 0 / 高亮细节 0**（`SDK_LUT_DETAIL=0x2210`）。
- **每次实际切换 LUT 都重置**为这组默认值（A→B、B→A、关闭后再选、切包后当前 LUT 变 Off 等）；手动调整只保留到下一次实际切换。
- 选中**当前同一个 LUT**再次确认不算切换，保留手动值；只打开列表、滚动、切包但当前 LUT 未变也不重置。
- 实现：addon 的 static 初值/reset 改为新默认；`a7r3_lut_select` 仅在选中的全局 LUT 变化（`g != g_selected_idx`）时先 `a7r3_lut_detail_reset()` 再 `push_live_apply()`；切包导致当前 LUT 不可见、刷新 SD LUT 导致选中清 0 时同样重置。`.ko` 不变（v2.4 的 ABI3 ko，`4b981e7f…`），addon 在 install/每次切换显式发 `FD_DETAIL SET`，无需重启相机。
- 验收：用户确认 A→B→A 每次都回到上述七项、同 LUT 重选保留手动值、同 LUT 内 Level -7↔+7 预览锐度明显变化、两张 JPEG 明显不同。
- 已知 anomaly：`state` 与 `copyB` 回读为 `01f90002000000`；`copyA` 被 av-cam 的原生 writer 覆盖（非默认值，baseline 亦如此）。v2.4.1 不声称三份拷贝都相等；预览/JPEG 实际效果已由用户确认。

## LUT 风格列表修复（v2.4）

- 现象：读取 SD 卡 LUT 包后，第 3 页「自定义 LUT 风格」只显示“关闭 + 第一个滤镜”；选「全部」也一样；退出第 7 类再进第 3 页后恢复正常（60 项）。
- 根因：原生第 3 页在 LUT 目录为空时就渲染并缓存了选项列表（当时只有“关闭 + 占位/第一项”）；之后扫描 SD 卡虽然 `a7r3_lut_count()` 已变 61，已打开的页面仍用旧缓存，直到离开再回到第 3 页才重新构建。
- v2.4 修复：在 Tab7 菜单首次出现、原生页面布局构建**之前**自动扫描一次 SD LUT 卡（`tab7_mlt_update_hook` 里 `a7r3_lut_rescan_sd_sync()`，仅一次）；这样进入第 3 页时目录/名字已经就绪，「自定义 LUT 风格」直接显示 60 项，选择包后仍按包过滤。
- 已验证（用户）：新注入后直接进第 3 页→自定义 LUT 风格，显示 **60 项**；选包后列表按包过滤正常。
- 若开机后插入 SD 卡再点「刷新 SD 卡 LUT 包」：如页面已渲染，退出第 7 类再进第 3 页一次即可刷新列表（与原现象相同的原生缓存行为）。`.ko` 不变；`.so` 为 v2.4 新构建 `fa458b41…`。

## LUT 细节（v2.3，PP Detail 移植）

- 原生菜单位置：第 7 类第 3 页末尾的独立二级菜单 **LUT细节**（与「LUT 参数调整」并列；不再嵌套在 LUT 参数调整内部，避免原厂 categorized 子菜单嵌套的崩溃）。
  - 第 1 页：细节等级（-7…+7）、模式（自动/手动）、V/H 平衡（-2…+2）、B/W 平衡（Type1…Type5）。
  - 第 2 页：限制（0…7）、Crispening（0…7）、高亮细节（0…4）。
- 浮窗：主面板第 8 行 **LUT细节**（左右调 Level）；ENTER 进入 7 行详情页；ENTER 提交关闭；详情页 MENU 返回主面板（保留修改），主面板 MENU 整体回滚。
- 选中 LUT 后，LUT 细节会把七个 PP Detail 字段写入 av-cam 的 PP Detail 状态/消费者副本，并作用于预览与直出 JPEG；关闭 LUT（选「关闭」）时恢复进入前的 PP Detail 状态。真机已确认：预览 Level +7↔-7 锐度明显变化；同参数下两张 JPEG 锐度不同；关闭 LUT 后恢复。
- 默认（**v2.4.4**）：**Level -7 / Mode Auto / V/H 0 / B/W Type1 / Limit 0 / Crispening 0 / High-light 0**（`0x200` / `00f90000000000`）；每次实际切换 LUT 重置为该组（同 LUT 重选保留手动值）。v2.4.2 起激活时同时接管/清零 Creative Style Sharpness，避免其叠加。
- 当前配对新 `.ko`（ABI3，**v2.4.4 `bd551cf2…`，39,492 B**；需冷启动）；旧 v2.3/v2.4.1 `.ko` 无 CS 接管/漂移重写，v2.4.2/v2.4.3 ko 无新默认值。
- 由于是直接状态覆写，使用 LUT 细节期间不要改相机 PP 的 Detail 设置；若改了，重新选一次 LUT/调整 LUT细节 可再覆写。Mode=Auto 时其余六项的自动优化语义尚未逐项验证；需要完整手动效果请用 Mode=Manual。
- LUT 细节复位：`恢复全部默认` 会同时复位 LUT Detail 并恢复 PP Detail 状态。
