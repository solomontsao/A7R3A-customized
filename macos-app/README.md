# A7R3A 拓展菜单注入器（macOS App v2.2）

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
