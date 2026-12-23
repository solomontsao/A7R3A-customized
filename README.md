# A7R3A-customized · V1.80 DisplayCal · macOS App v2.4.4

Sony **ILCE-7RM3A（A7R3A）** 原生第 7 类「拓展菜单」完整移植版 + 屏幕校色 + 水平仪/直方图同显 + macOS 注入 App。

- 适用固件：**fw 1.00 / build `37161_01.2021032401`**；其他机型/固件不要使用。
- **纯 RAM**：不写 Flash / Backup / NVRAM；断电或拔电池即恢复。
- 版本：`V1.80 DisplayCal`（在 2026-12-18 的 A7R3A 集成修订；菜单内版本行仍是上游的 `V1.80`）。
- macOS App：**v2.4.4**（2026-12-23，LUT 细节默认更新为 **-7 / 自动 / 0 / Type1 / 0 / 0 / 0**，每次切换 LUT 重置；**新 `.ko` 需冷启动**；v2.4.3 / v2.4.2 / v2.4.1 / v2.4 / v2.3 / v2.2 / v2.1 / v2.0 release 保留为历史）。
- 基于 [1219864497a-tech/A7R3A-expanded-menu](https://github.com/1219864497a-tech/A7R3A-expanded-menu) V1.80（commit `f026721`）。
- 旧 MD3 研究已归档到 [`legacy-md3/`](legacy-md3/)，不要再用旧 `build/demo_a7r3a_final_sfx.so` 作为本版安装包。

---

## 1. 本版亮点

| 功能 | 状态 | 说明 |
|---|---|---|
| **屏幕校色** | ✅ 已验证 | 第 3 页 → 屏幕校色（2 页）：6 预置配方 + 5 参数（色温/色调/饱和度/对比度/伽马，-30..+30）。VPH CCM A + 3×33 1D LUT；LCD↔EVF 自动重施；关闭/恢复默认回 stock |
| **水平仪 + 直方图同显（双显）** | ✅ 已验证 | 第 1 页第 2 行开启；退出菜单按 DISP 切到电子水平仪档，同时显示水平仪和直方图。修了 A7R3A 直方图 WID（`0xd9d2f364`）+ 2380B 双显载荷 |
| **SD 卡 LUT** | ✅ 已验证 | 第 3 页 → **SD 卡 LUT 包**（v2.1：空列表时打开即自动扫描）；6 包 / 60 looks 加载、Kodak 生效、关闭恢复、重复刷新通过 |
| **LUT 细节（PP Detail）** | ✅ 预览/JPEG 通过 | v2.3：第 3 页独立「LUT细节」/ 浮窗第 8 行；Level -7..+7 + Mode/VH/BW/Limit/Crispening/Highlight；Level A/B 预览可见、两张 JPEG 不同、关闭 LUT 恢复 |
| **LUT 细节默认值（v2.4.4）** | ✅ 用户实测 | 新默认 **-7 / 自动 / 0 / Type1 / 0 / 0 / 0**（bits `0x200` / raw `00f90000000000`）；每次实际切换 LUT 重置；同 LUT 重选不重置；A→B 重置已 STAT 验证 |
| **CS Sharpness 接管（v2.4.2）** | ✅ 用户实测 | PP=关时 Creative Style Sharpness 不再叠加 LUT Detail；激活时保存/清零 CS state+snapshot，热钩子回读重写 PP/CS 漂移，关闭恢复 pre-LUT 基线 |
| **冷启动 LUT 列表（v2.4.2）** | ✅ 用户实测 | 自动扫描失败不再永久 latch，最多 8 次重试；冷启动首次进第 3 页直接 60 项 |
| **快门音效 SFX** | ✅ 触发模式通过 | v2.2：A/B/C（机械/电子/均启用）自定义音正常；机械快门+电子前帘时「电子快门启用」不触发自定义音（但机械本体声仍在）；SD WAV 未复测 |
| **画幅遮罩** | ⚠ 4:3 通过 | 第 2 页第 6 行 → 4:3 / 1:1 / 2.35:1 与 3 种样式；4:3 用户确认，其余未逐项确认 |
| **B门 14-bit RAW** | ⚠ 开关通过 | 第 1 页第 6 行开关/状态通过；未解码验证 14-bit RAW 文件 |
| **STAPLE 增强** | ✅ 跟踪通过 | 第 2 页第 2 行；用户确认 AF-C 跟踪正常，`SDK_STAPLE_HITS=0xd26` |
| **App 自动恢复（v2.4）** | ✅ 实测 | 相机离开 VM / host 0d99、旧 bridge 句柄失效时，点「检测 VM」自动 attach + 重启 bridge；原场景约 5s 恢复，注入 RC0 |
| **LUT 风格列表（v2.4）** | ✅ 用户实测 | 进入 Tab7 先在布局前扫描 SD LUT；第 3 页「自定义 LUT 风格」直接显示 60 项，选包过滤正常（修掉扫描前缓存只显示 2 项） |
| 菜单触摸 | ✅ 基础通过 | 点选/滑动；Fn 2×6、双指、A5 滑动的逐项复测未做 |
| EV 拨盘屏蔽 / 回放焦点 / 回放波形 / 5GHz WiFi / UI 60fps / 手势 / LUT 浮窗 | ◐ 继承 V1.80 | 源码已编入，日志 ready 正常；本轮未逐项人工复测 |

**没有验证的不要当作已验证。** 详细证据和每项边界见 [`docs/VERIFICATION.md`](docs/VERIFICATION.md)。

### 本轮修复的重要问题

- **校色全零黄绿**：CCM 系数 11-bit 高低位序错误 + word4 越界 UB 导致编译器删掉 c8 store + 1D LUT 第 33 点错误；已修并加入全零精确 stock passthrough。
- **VFP SIGILL**：`-mfloat-abi=softfp` 的 VFP 指令会导致相机进程 SIGILL；最终使用 soft-float + compiler_rt。
- **LUT 刷新卡死**：`acquire_drive()` 在 `get_drv` 成功后提前 return 漏解锁，第一次 `B:\LUT` 泄漏设备锁，第二次 `B:\ZVC` 死锁。已改为按 mount mask 扫描并所有路径 unlock；启动扫描延迟。
- **SFX / 画幅遮罩缺失偏移**：补齐 ObjSystemSound 6 个 vtable offset、画幅遮罩 8 个 grid offset 及 setSize Thumb 位；恢复第 2 页遮罩二级菜单。
- **双显未生效**：上游使用了 A7R3 的 `WID_HISTOGRAM=0xc96d8ddc`；A7R3A 实测是 `0xd9d2f364`，且缺少 runtime dual-HUD payload。已改 ID、内嵌 2380B fallback、启动时上传 runtime payload，并增加 `SDK_DUAL_*` 遥测。
- **App 连接自动恢复（v2.4）**：v2.3 报错 `VM bridge 在运行，但相机句柄已失效/相机不在 VM 中` 不是 v2.3 回归（v2.2 App/Bridge 字节相同）。根因是相机离开 VM 后旧 bridge 仍缓存句柄；20:15 报错时 host 0d99、VM 无 Sony、11:37 bridge 存活。v2.4 在「检测 VM/注入」自动做 Parallels USB attach → 确认 guest lsusb → 仅重启 bridge listener → ping；实测 5s 恢复、注入 RC0。
- **LUT 风格列表修复（v2.4）**：原生第 3 页在扫描前已渲染并缓存 2 项；进入 Tab7 时先在布局前扫描 SD LUT，列表直接 60 项、按包过滤；用户实测通过。
- **CS Sharpness 接管 + 冷启动 LUT 列表（v2.4.2）**：PP=关时 Creative Style Sharpness 仍叠加（+3 使 LUT Detail -7 仍锐）；v2.4.2 新 `.ko` 在 LUT Detail 激活时保存/清零 CS state `0x64611D5A` 与活跃 snapshot `0x6419F262`，热钩子回读 PP state/copyB/CS 并在漂移时重写（`generation`/`load_busy`/签名门控/失败上限），关闭恢复 pre-LUT CS 基线；用户实测 -7 变软、+7 更锐、关闭 +3 恢复。另：冷启动自动扫描改为 8 次有界重试，首次进第 3 页 60 项。`.ko` 更新需重启。
- **LUT 细节默认值（v2.4.4，B 方案）**：默认 **-7 / 自动 / 0 / Type1 / 0 / 0 / 0**（`0x200` / `00f90000000000`）；每次实际切换 LUT 重置；同 LUT 重选保留手动值；用户确认显示与 24→25/回 24 重置。**Mode=Auto 下旧 Level/CS 画面 A/B 未重测**（旧证据是 Manual）。
- **LUT 细节（v2.3）**：PP Detail 七项通过 ABI v3 `FD_DETAIL` 写入 av-cam 状态 `0x64611836..3c` 及两个消费者拷贝；Level +7↔-7 预览锐度明显变化、JPEG 不同、关闭 LUT 恢复（`ovr=0`）。静态逆向确认 YDET 是亮度检测，不是 Detail；真正写入 `0x63bd1d40` / 候选打包器 `0x638793f8`、`0x638be950`。
- **SD 卡 LUT 包打不开（v2.1）**：延迟 SD 扫描后刚注入时 `g_pack_num=0`、`a7r3_lut_pack_count()=1`；打开包列表只显示空“全部”。v2.1 打开「SD 卡 LUT 包」时若列表为空会自动执行 `a7r3_lut_rescan_sd_sync()`，再刷新节点数量；扫描失败时包索引也归零。
- **快门音效“仍会响”调查（v2.2）**：v2.2 实测 电子快门启用 + 机械快门(电子前帘开) 的按下窗口没有自定义 SFX 触发（`MECH_SKIP=2`，无 `TRIG_STATE/TRIG`；试听的 PLAY 另计），用户确认声音是机械快门本体；并加固：触发前重读静音状态、非 2 值清旧状态、100ms 轮询、触发快照、EFCS 独立诊断日志。

---

## 2. 下载与安装（macOS App v2.4.4）

### 推荐：GitHub Release

到 [Releases · V1.80-DisplayCal-v2.4.4](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4.4) 下载（旧版保留：[v2.4.3](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4.3)、[v2.4.2](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4.2)、[v2.4.1](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4.1)、[v2.4](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4)、[v2.3](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.3)、[v2.2](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.2)、[v2.1](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.1)、[v2.0](https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal)）：

- **`A7R3A-ExpandedMenu-macOS-v2.4.4.zip`** — macOS App v2.4.4（含 VM-Bridge、README、GPL 许可；约 134MB）
- `addon_lut.so`、`a7r3_fl4_r3a.ko`、`dual_hud_payload.bin`、`SHA256SUMS.txt` — 手动/高级用运行时文件
- 源码在本仓库 [`expanded-menu/`](expanded-menu/)；[`macos-app/`](macos-app/) 是 App 的 Swift/Python 源码。

> App 为 ad-hoc 签名，未做 Apple 公证。首次打开若被 Gatekeeper 拦：右键 → 打开。  
> 首次连接 VM 地址时 macOS 会弹「允许 A7R3AInjector 查找本地网络中的设备？」→ 选「**允许**」（这是必需的系统权限，App 不能代点）。

### 前置环境

1. macOS 15+（当前 App 构建为 arm64）。
2. Parallels Desktop / UTM 的 Ubuntu VM，相机 USB 直通给 VM（VM 的 `lsusb` 应看到 `054c:0d99` 或 `054c:0336`）。
3. VM 装依赖：
   ```bash
   sudo apt update
   sudo apt install -y python3-usb python3-pycryptodome
   ```
4. 用 App 内 `Contents/Resources/VM-Bridge/`（或 zip 里的 `VM-Bridge/`）启动 bridge：
   ```bash
   cd VM-Bridge
   /usr/bin/python3 -u r3a_rpc_bridge.py
   ```
   看到 `BRIDGE_READY` 后保持终端运行；默认地址 `10.211.55.5:9999`。

### 使用 App

1. 打开 **`A7R3A Expanded Menu.app`**。
2. 点「检测 VM」→ 看到 `im.elf PID = 155` 即连接成功。
3. 点 **「一键注入拓展菜单」**（检测到相机会自动注入）。
   App 自动依次：
   - `insmod a7r3_fl4_r3a.ko`（LUT / BULB14 / STAPLE 的内核模块；5/5 hooks）；
   - 上传 `dual_hud_payload.bin`；
   - 上传并 dlopen `A7R3A-expanded-menu.so`。
4. 相机上：**MENU → 第 7 类 → 拓展菜单**。
5. **LUT**：第 3 页点「SD 卡 LUT 包」（空列表会自动扫描并打开包列表；也可手动「刷新 SD 卡 LUT 包」）。SD 卡根目录 `LUT/` 或 `ZVC/`，支持 `.bin` 或 v1 `.zplook`；不支持 `.cube` 和 v2 `.zplook`。
6. **双显**：第 1 页第 2 行开启 → 退出菜单 → 按 DISP 到电子水平仪档 → 应同时看到水平仪+直方图。
7. **校色**：第 3 页 → 屏幕校色 → 启用；配方/参数在第 1/2 页。
8. **遮罩**：第 2 页第 6 行 → 实时取景画幅遮罩。

> App 会显示日志。若注入时出现瞬态 USB 错误，App 会自动重试（最多 3 次）；仍失败就重启 bridge/相机后再试。

### 手动恢复 / 卸载

- App 点「卸载模块」：写入 `/tmp_bt/addon_quit`，恢复 hooks。
- 相机断电/拔电池 10 秒：清除全部 RAM 注入（包括 fl4 内核模块；该模块**不能 rmmod**）。
- 不要尝试 `rmmod a7r3_fl4`。
- 关于 Windows 命令行 / 手动 CLI 注入及更细的故障排查：见 [`docs/USAGE.md`](docs/USAGE.md)。

---

## 3. 菜单地图

**MENU → 第 7 类 → 拓展菜单**（滑动翻页，一屏 6 行）

**第 1 页**
1. 屏蔽曝光补偿波轮
2. **水平仪与直方图同显** ← 本轮修复
3. 相册显示增强 → 相册显示焦点位置（关/小/大）· 相册显示波形图（关/绿/白）
4. 菜单触摸控制
5. UI 60fps 加速
6. **B门 14-bit RAW**

**第 2 页**
1. 快门音效设置 → 快门自定义音效 / 选择快门音效 / 快门音效音量 / 试听当前快门音效 / 刷新 SD 卡音效列表
2. **STAPLE 增强**
3. 5GHz WiFi（关 / 自动 / 36 / 44 / 149 / 161）
4. 恢复全部默认设置
5. 插件版本 V1.80
6. **实时取景画幅遮罩** → 实时取景画幅遮罩（关 / 4:3 / 1:1 / 2.35:1）· 遮罩显示样式（半透明 / 纯黑 / 仅框线）

**第 3 页**
1. **LUT 参数调整** → 第1页：打开实时 LUT 浮窗 / 浮窗唤出键 / 浮窗停靠位置 / 半按快门退出浮窗；第2页：LUT 强度 / LUT 对比度 / LUT 饱和度 / LUT 高光 / LUT 阴影 / LUT 褪色
2. SD 卡 LUT 包
3. 自定义 LUT 风格
4. 刷新 SD 卡 LUT 包
5. **屏幕校色** → 第1页：启用屏幕校色 / 配方预设 / 色温 / 色调；第2页：饱和度 / 对比度 / 伽马 / 恢复默认配方

预设：自定义 / D65 标准 / 苹果 P3 / 清晰冷白 / 户外高对比 / 低饱和。

---

## 4. 安全、支持范围与已知限制

- **仅 ILCE-7RM3A fw 1.00 / build 37161_01.2021032401**；A7R3 v3.10 或其它固件不要用。
- 纯 RAM：拔电池/重启后全部设置、校色、LUT、BULB14、STAPLE、遮罩都消失；需重新注入。
- 每次开机注入一次；旧 `addon_quit` 后重注入需等待退出完成（App 已处理）。
- 屏幕校色只写 VPH（LCD/EVF）；未验证 HDMI / RAW / 视频；属于相对 stock 的调色，不是色度计校准。
- LUT 颜色正确性未做色差标定；SD WAV、遮罩其余比例/样式、BULB14 实际 14-bit 文件、Fn 触摸/手势、5GHz 吞吐等未逐项复验。
- 单台 A7R3A 验证；跨机身校色基线未验证。
- 不含 Sony 固件，不含固件派生库（`sysroot` 的 glibc 需自行从相机提取）；不提供任何 Sony 二进制。
- **GPL-3.0** 整体发布；第三方来源和许可见 [`docs/SOURCES.md`](docs/SOURCES.md) 和 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。

---

## 5. 文档索引

| 文档 | 内容 |
|---|---|
| [`docs/VERIFICATION.md`](docs/VERIFICATION.md) | 本轮真机验收、证据日志、未验证项 |
| [`docs/SOURCES.md`](docs/SOURCES.md) | 技术来源、commit pin、第三方许可 |
| [`docs/UPSTREAM-DELTA.md`](docs/UPSTREAM-DELTA.md) | 相对上游 V1.80 的本地改动清单 |
| [`docs/USAGE.md`](docs/USAGE.md) | App / 手动 CLI 注入、故障排查、恢复 |
| [`docs/BUILD.md`](docs/BUILD.md) | 源码编译、工具链、已知不可复现项 |
| [`docs/reports/`](docs/reports/) | 校色/完整移植修复报告全文 |
| [`tests/evidence/`](tests/evidence/) | 关键验收日志（gzip） |
| [`macos-app/README.md`](macos-app/README.md) | App 内置使用说明 |
| [`legacy-md3/ARCHIVED.md`](legacy-md3/ARCHIVED.md) | 旧 MD3 研究与最终构建（历史） |
| [`expanded-menu/`](expanded-menu/) | 最新完整源码树（上游 V1.80 + 本版修复） |
| [`CHANGELOG.md`](CHANGELOG.md) | 版本记录 |

---

## 6. 目录结构

```
README.md
CHANGELOG.md
LICENSE                    GPL-3.0
THIRD_PARTY_NOTICES.md
docs/                      本版文档、报告、证据
dist/                      addon_lut.so / a7r3_fl4_r3a.ko / dual_hud_payload.bin / SHA256SUMS
expanded-menu/             完整源码树（上游 V1.80 + 本版本地修复 + .toolchain）
macos-app/                 Swift / Python 源码、使用说明（App zip 在 Release）
legacy-md3/                旧 MD3 研究源码与构建（归档）
tests/evidence/            验收日志 gzip
```

## 7. 主要校验值

| 文件 | 大小 | SHA-256 |
|---|---:|---|
| `dist/addon_lut.so` | 1,848,492 B | `0d4d8d40b26897b951d6d90fa7718566dc579aba6aa7f7cff71f9ebdbad5cb6c` |
| `dist/a7r3_fl4_r3a.ko` | 39,492 B | `bd551cf202b0c35f3627844e80010e6557a4d307285cf1ec65f78a34d26babcd` |
| `dist/a7r3_fl4_r3a_probe.ko` | 36,288 B | `28051bf8bb65e6349013af945812a322ad1e2b0ae956886f3b6e2ca2d3b89793` |
| `dist/dual_hud_payload.bin` | 2,392 B | `9f3218d5231a5b78fa5cfb8976db480b2527e5e919cf2d6ae4ae13b064ec4bc1` |
| `A7R3A-ExpandedMenu-macOS-v2.4.4.zip` | 134,712,823 B | `ee2bf16051f80628817015de93045594a8b95fa56644b7916692e234ca1ea16f` |

> 校验文件见 `dist/SHA256SUMS.txt` 与 Release 的 `SHA256SUMS.txt`。

> 旧 release：v2.4.3 <https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4.3>；v2.4.2 <https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4.2>；v2.4.1 <https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4.1>；v2.4 <https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.4>；v2.3 <https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.3>；v2.2 <https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.2>；v2.1 <https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal-v2.1>；v2.0 <https://github.com/solomontsao/A7R3A-customized/releases/tag/V1.80-DisplayCal>。

## 8. 技术来源

- [1219864497a-tech/A7R3A-expanded-menu](https://github.com/1219864497a-tech/A7R3A-expanded-menu) — V1.80 菜单框架、菜单触摸、SFX、画幅遮罩、LUT 等；GPL-3.0。
- [Kevin2651486613/a7r3-ram-extension-menu](https://github.com/Kevin2651486613/a7r3-ram-extension-menu) — 原生第 7 类 / MD3 / 早期 A7R3A 移植研究。
- 本仓库旧 MD3 源码与 A7R3A 偏移研究（`legacy-md3/`）。
- ZVE10-Plugin 校色公式/参数映射（GPL-3.0，研究参考）；详见 `docs/SOURCES.md`。
- 感谢 Sony A7R3A 固件研究社区；本项目不包含 Sony 固件或固件派生库。

**免责声明**：本项目仅用于个人设备研究、备份与自定义。刷机/注入有风险；请自行评估并做好备份。作者不对设备损坏负责。
