# A7R3A 拓展菜单注入器（macOS App v2.3）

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

## LUT 细节（v2.3，PP Detail 移植）

- 原生菜单位置：第 7 类第 3 页末尾的独立二级菜单 **LUT细节**（与「LUT 参数调整」并列；不再嵌套在 LUT 参数调整内部，避免原厂 categorized 子菜单嵌套的崩溃）。
  - 第 1 页：细节等级（-7…+7）、模式（自动/手动）、V/H 平衡（-2…+2）、B/W 平衡（Type1…Type5）。
  - 第 2 页：限制（0…7）、Crispening（0…7）、高亮细节（0…4）。
- 浮窗：主面板第 8 行 **LUT细节**（左右调 Level）；ENTER 进入 7 行详情页；ENTER 提交关闭；详情页 MENU 返回主面板（保留修改），主面板 MENU 整体回滚。
- 选中 LUT 后，LUT 细节会把七个 PP Detail 字段写入 av-cam 的 PP Detail 状态/消费者副本，并作用于预览与直出 JPEG；关闭 LUT（选「关闭」）时恢复进入前的 PP Detail 状态。真机已确认：预览 Level +7↔-7 锐度明显变化；同参数下两张 JPEG 锐度不同；关闭 LUT 后恢复。
- 默认：Level 0 / Mode Auto / V/H 0 / B/W Type3 / Limit 7 / Crispening 0 / High-light 0。选中 LUT 即应用这组默认 Detail（可能改变旧版 LUT 的默认锐度观感）；请按需调节。
- 仅与 v2.3 的 `a7r3_fl4_r3a.ko`（ABI v3）匹配；旧 `.ko` 下 LUT 细节不可用（`SDK_LUT_ABI_MISMATCH=3`）。
- 由于是直接状态覆写，使用 LUT 细节期间不要改相机 PP 的 Detail 设置；若改了，重新选一次 LUT/调整 LUT细节 可再覆写。Mode=Auto 时其余六项的自动优化语义尚未逐项验证；需要完整手动效果请用 Mode=Manual。
- LUT 细节复位：`恢复全部默认` 会同时复位 LUT Detail 并恢复 PP Detail 状态。
