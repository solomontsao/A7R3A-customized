# 使用 / 注入 / 排查

## A. 推荐：macOS App

1. 需要 macOS 15+ arm64、Parallels/UTM Linux VM、相机 USB 直通到 VM。
2. VM 中装依赖：`sudo apt install -y python3-usb python3-pycryptodome`。
3. 使用 App 内 `Contents/Resources/VM-Bridge/` 启动 bridge：
   ```bash
   cd /path/to/VM-Bridge
   /usr/bin/python3 -u r3a_rpc_bridge.py
   ```
   看到 `BRIDGE_READY`。
4. 打开 `A7R3A Expanded Menu.app`，VM 地址 `10.211.55.5` / 端口 `9999`。
5. 「检测 VM」→ `im.elf PID = 155`；「一键注入拓展菜单」。
6. 首次 macOS 会询问「允许 A7R3AInjector 查找本地网络中的设备？」→ 必须点**允许**。
7. 相机上 **MENU → 第7类 → 拓展菜单**。

App 先读取相机 `/version.txt`，确认 build **`37161_01.2021032401`** 后才继续（固件不匹配直接停止，不加载 fl4、不注入）。

App 自动执行：
- 上传并 `insmod a7r3_fl4_r3a.ko`（如尚未加载）；
- 上传 `dual_hud_payload.bin`；
- 上传并 dlopen `A7R3A-expanded-menu.so`；
- 日志显示成功；最多重试 3 次瞬态 USB 错误。

### 卸载 / 恢复

- App 的「卸载模块」写 `/tmp_bt/addon_quit`，恢复 hooks。
- 完全恢复：拔电池 10 秒 / 重启相机；fl4 `.ko` **不能 rmmod**。
- 若卡死：直接拔电池 10 秒。

### 快门音效模式的含义（v2.2 说明）

- `快门自定义音效` 的 `电子快门启用` 只决定**自定义音效**在哪些快门模式下播放；机械快门（包括电子前帘开启）本身仍有相机机械快门声，无法由本插件消除。
- 要真正无声：使用相机的「静音拍摄 / 电子快门」。
- 想听自定义音：设置为 `机械快门启用`（机械/电子前帘）或 `均启用`；`电子快门启用` 只在静音拍摄=开时播放。
- v2.2 每次触发前读取静音状态，`SDK_SFX_TRIG_STATE=(mode<<16)|(es<<8)|raw`；`SDK_SFX_MECH_SKIP` 表示按下被模式过滤；`SDK_SFX_EFCS_VAL` 是独立电子前帘状态（仅诊断，EFCS 属机械快门）。

## B. 手动命令行（高级 / 排错）

运行时文件在仓库 `dist/`：

- `addon_lut.so`（完整菜单 + 校色 + 双显）
- `a7r3_fl4_r3a.ko`（LUT / BULB14 / STAPLE 内核模块）
- `dual_hud_payload.bin`（双显 runtime payload；`.so` 已内嵌同一份 fallback）

用与 App 相同的 helper（在 App 的 `Contents/Resources/app/app_inject.py`）或上游 `expanded-menu/host/r3a_inject.py`。
上层调用顺序必须是：

```
bridge 已就绪
→ 确保 /tmp_bt 为 16MiB tmpfs
→ 写入 addon_quit 让上一实例退出，等待 2–3 秒
→ upload + insmod a7r3_fl4_r3a.ko（若未加载）
→ upload dual_hud_payload.bin
→ deploy addon_lut.so（deploy_ram.cmd_deploy）
→ 读取 /tmp_bt/addon.log
```

可用 App 内的 `Resources/app/app_inject.py --inject`（会完整执行上述步骤）。
也可用上游 `expanded-menu/host/r3a_inject.py`，但它不一定自动上传双显 payload；若走该路径，需先上传：
`/tmp_bt/dual_hud_payload.bin`，再部署 `.so`。

### 检查成功标志（/tmp_bt/addon.log）

```text
SDK_PF_BAD=0x0
SDK_IOCTL_RC=0x1
SDK_TAB7_INSTALLED=0x1
SDK_DUAL_PAYLOAD_OK=0x1
SDK_DUAL_HOOKS=0x1
SDK_LUT_READY=0x10000
SDK_BULB14_READY=0x10000
SDK_STAPLE_READY=0x10000
SDK_DCAL_READY
SDK_DCAL_THREAD=0x1
```

屏幕校色：`SDK_DCAL_ON` → `SDK_DCAL_APPLY_MODE=0` → `SDK_DCAL_APPLY` → `SDK_DCAL_EQ_TARGET=1`。  
双显：`SDK_DUAL_HUD=0x1`、`SDK_DUAL_MODE=0x4`、`SDK_DUAL_PARSE/GATE1/ROUTE` 增长。  
LUT：`SDK_LUT_PACKNUM=0x6`、`SDK_LUT_LOADED=0x3ce24b9a`。

## C. 常见故障

| 现象 | 处理 |
|---|---|
| `App: No route to host` / `bridge ping 失败` | 确认 VM 地址；确认 bridge 在运行且 `lsusb` 能看到 Sony；重启 bridge。v2.4 手动「检测 VM」会自动尝试恢复。 |
| 首次 App 没有反应 | macOS 权限弹窗未点允许；到系统设置→隐私与安全性→本地网络，允许 A7R3AInjector。 |
| `SDK_ALREADY_LOADED` / `SDK_TAB7_BAD_ROOT` / hook mismatch | 同一 boot 装载过旧实例或溢出槽位；App 会先发 addon_quit；仍失败就重启相机（拔电池 10 秒）后重注入。 |
| `/tmp_bt 不是 tmpfs` 或 `Senser file control error 130` | 瞬态 USB/terminal 错误；App 会自动重试。持续出现时重启 bridge（VM 内 `fuser -k 9999/tcp` 再启动）。 |
| 第3页「自定义 LUT 风格」只显示关闭+第一项 | v2.4 已修：进入第 7 类时先自动扫描 SD LUT 再布局；若刚插卡/刷新后仍短，退出第 7 类再进第 3 页一次。 |
| `VM bridge 在运行，但相机句柄已失效/相机不在 VM 中` | v2.4：点「检测 VM」会自动尝试 Parallels USB attach + 重启 bridge（约 5–40 秒）。若失败：① `lsusb` 看 VM 是否有 Sony；② `prlctl set "Ubuntu 24.04 ARM64" --device-connect "ILCE-7RM3A"`；③ VM 内 `fuser -k 9999/tcp; cd /tmp/vmbridge && /usr/bin/python3 -u r3a_rpc_bridge.py`；看到 `BRIDGE_READY` 后再点「检测 VM」。相机离开 VM/重启后必须重启 bridge。 |
| 双显灰 / `SDK_DUAL_NO_PAYLOAD_BIN` | 确认用最终 `28ca1ebd…` 的 .so；该 .so 内嵌 payload fallback。若自定义构建，需上传 `dual_hud_payload.bin` 或编译时包含 fallback header。 |
| LUT 扫描卡死 | 旧版 bug；最终版已修（设备锁泄漏）。若仍卡，先拔电池；确保用 `28ca1ebd…` / 最新版。 |
| LUT 无列表 | 确认 SD 根目录 `LUT/` 或 `ZVC/`，格式 `.bin`（ZVLOOK01）或 v1 `.zplook`；`.cube` 不支持；v2 zplook 不支持。 |
| 卸载不彻底 | fl4 不能 rmmod；断电 10 秒。 |
| macOS 提示 App 已损坏 | 这是 ad-hoc 签名被 Gatekeeper 拦；右键→打开，或 `xattr -dr com.apple.quarantine "…app"`。 |

## D. 版本与兼容性

- 仅 ILCE-7RM3A fw 1.00 / build `37161_01.2021032401`。
- 不要用 `--force` 跳过固件/机型检查。
- 本项目为纯 RAM 研究；断电恢复全部为相机自有状态。

### LUT 细节（v2.3）

- 第 7 类第 3 页末尾 → **LUT细节**（独立二级菜单）：第 1 页 细节等级/Mode/V/H/B/W；第 2 页 限制/Crispening/高亮细节。
- 长按 Fn 浮窗 → 第 8 行「LUT细节」→ 左右 Level，ENTER 进入完整 7 行；ENTER 提交，MENU 返回/回滚。
- 默认（**v2.4.4**）：**Level -7 / Mode 自动 Auto / V/H 0 / B/W Type1 / Limit 0 / Crispening 0 / 高亮细节 0**（`0x200` / `00f90000000000`）；每次实际切换 LUT 重置（同 LUT 重选保留手动值）。v2.4.2 起激活时同时保存/清零 Creative Style Sharpness，关闭恢复 pre-LUT 基线（激活期间改 CS 不生效）。选中 LUT 后生效（预览 + JPEG）；选「关闭」恢复原 PP Detail。
- 若改过相机 PP Detail 或切换 PP，重新选一次 LUT 或重新调 LUT细节 可重新覆写；新 `.ko` ABI 3 必须与 v2.3 `.so` 成对。
