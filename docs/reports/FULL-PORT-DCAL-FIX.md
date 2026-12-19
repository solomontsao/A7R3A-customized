> 注：本报告定稿于 2026-12-18 17:02（当时 .so=3a9f3bda…）。随后完成了双显（WID 0xd9d2f364 + payload fallback），最终 .so 为 e1ddca64… / 1,796,464 B（后 v2.1 更新为 f20c2c2f… / 1,796,456 B；v2.2 更新为 e951e439… / 1,797,664 B）；最终验收见 `docs/VERIFICATION.md` 与 `docs/reports/DUAL-HUD-FIX.md`。

# A7R3A 完整移植 + 屏幕校色零点修复（多智能体验收）

日期：2026-12-18  
基线：A7R3A-expanded-menu V1.80  
构建：`a7r3a-expanded-menu-work/shallow/build/addon_dcal_full.so`
（1,792,892 B，sha256 `3a9f3bda...`）

## 1. 校色全零黄绿根因

多智能体复核发现两个独立叠加的错误：

1. **编译器的 UB 把 word4 的 store 优化掉**
   - 旧代码打包第 9 个系数时对 `out[3][0]` 越界读取（i=4）。
   - Clang -O2 因此删除了 `g_target_ccm[4]` 的存储；目标 CCM word4 变成 0。
   - 硬件的 CCM 最低 3 位随之变残，蓝行被清零，画面整体黄绿。
   - 证据：旧 `.so` 的 symbol 中缺 `g_target_ccm.4`，write_target 内联为 store 0 到 0x310。

2. **CCM 系数位序反了**
   - A7R3A av-cam loader：`c0=高 11 位(word0)`, `c1=低 11 位(word0)`, ...,
     `c7=低 11 位(word3)`, `c8=低 11 位(word4)`；`c9` 不用。
   - 旧代码按低位优先解码/打包，导致 stock identity 被解析成 rank-2 矩阵；
     即使没有 word4 UB，Apple P3 等预设也输出错误颜色。
   - 已改为高 11 位优先 pair 打包，c8 占 word4 低 11 位，word4 高 11 位 0。
   - 正确 Apple P3 目标词：
     `0x026c07d6 0x07f807ee 0x020607f9 0x07ef07de 0x000001fd`。

3. **1D LUT 第 33 点**
   - 旧代码在 i=32 时 clamp i0=31，仍用已变换的 v[31]，第 33 点错。
   - 已改为直接使用节点 v[i]；端点 2047 保留。

4. **全零参数 passthrough**
   - 五个参数全为 0 时直接 copy stock CCM + stock LUT（LCD/EVF 各自），
     不再经过浮点/浮点近似，保证与关闭完全一致。
   - 修复了 target==stock 时“每 tick 重写 + 日志风暴”：仅在“需要应用”或
     “stock 且目标不是 stock”时才写。

5. **并发/重入**
   - 主循环与 worker 双 tick 已去掉主循环 tick，只保留独立 worker。
   - 加 spinlock 保护 menu set_* 与 tick，避免 need_apply race。
   - remove 先设 ready=0，不 munmap，避免 worker 访问已解除映射。

6. **VFP**
   - 早版用 `softfp` 生成 VFP 指令，相机 im.elf 收 SIGILL（SDK_FAULT=4）。
   - 最终使用 soft-float + 自行编译的 compiler_rt（`libcompiler_rt_pic.a`）；
     强未定义 0；0 fault。

## 2. 完整移植补全

### SFX
- 6 个 ObjSystemSound vtable offsets 补齐：
  - STOP slot 0x011E0CB8 -> real 0x002928BD
  - RESUME slot 0x011E0CD8 -> real 0x002927A1
  - SUSPEND slot 0x011E0CDC -> real 0x002925F1
- 启动日志：`SDK_SFX_PM_HOOK=0x1` / `SDK_SFX_INSTALL_OK`。
- 用户试听：能听到声音。

### 画幅遮罩
- 8 个 ACT_IconGridLine vtable/函数 offsets 补齐：
  - VT_DTOR1 0x0089BB78, VT_DTOR0 0x0089BB7C, VT_UPDATE 0x0089BCB8
  - DTOR1_REAL 0x0048C501, DTOR0_REAL 0x0048C54D, UPDATE_REAL 0x0052DC69
  - UPDATE_IMPL 0x0052D9F1, HAS_DIRTY 0x0052DC11
- 修正 `VU2_PAS_GRID_SET_SIZE` 的 Thumb 位：0x005447DD（vtable 实际值）。
- 使用干净 upstream frame_mask 源码（移除调试 gate/自递归），几何固定 640×480。
- 菜单重新加入：第 2 页第 6 行「实时取景画幅遮罩」→ 4:3/1:1/2.35:1 + 样式。
- 用户验收：菜单能进入，4:3 遮幅正常；`SDK_MASK_INSTALLED=1`，无 fault。

### 其他
- `a7r3a_entry.c` 清理路径改为无条件清理所有已安装模块（不再只在 addon_new 下）。
- `build.ps1`：display_cal 加入公共源，链接 compiler_rt。
- 所有被 P5 补丁的 6 个模块已提升进 local/modules（dual_hud/frame_mask/gesture/pb_focus/perf_fix/shutter_sfx），避免 clean build 丢偏移。
- build/src 已无 TODO(rebase) 于 compiled modules（legacy entry_cert 未编译）。

## 3. 实测结果（clean RAM，addon_nolut gate）

- `SDK_PF_BAD=0`、`SDK_IOCTL_RC=1`、`SDK_TAB7_INSTALLED=1`
- SFX 安装成功、`SDK_SFX_PM_HOOK=1`、试听有声
- 画幅遮罩 `SDK_MASK_INSTALLED=1`、4:3 正常
- 校色：全零 = 与关闭一致（用户确认）
- 校色：苹果 P3 = 有控制的暖/艳变化，无异常黄绿（用户确认）
- 0 fault
- 测试后当前相机：校色关、遮罩关、画面 stock。

## 4. 剩余限制

- LUT：已延迟启动扫描（避免上游 ISSUE-TOUCH-V132 启动卡死），并修复手动刷新卡死：
  - 根因：a7r3_lut.c acquire_drive() 在 g_fsys_get_drv 成功后（get_drv 内部已
    fsysDep_LockDevice 锁定设备）提前 return，漏 unlock；第一次 B:\LUT 泄漏 B 锁，
    第二次 B:\ZVC 再 get_drv 阻塞在 pthread_mutex_lock。
  - 修复：get_drv 成功后立即 get_mutex；所有 pm_readable/nflash/state 拒绝路径均
    g_fsys_unlock_dev；按 mount mask（0x3 = A/B）枚举、包含 A 盘（SD 实际由 A 的
    pf_main=E: 映射）；读 fs_type=drv+0x920、state=*(drv+0x135c)&0x140；增加
    SDK_LUT_DRIVES/DRV/MUT/ACQ/SKIP_*/TRY_RET breadcrumbs。
  - 实测：SD 加载 6 包 60 looks（SDK_LUT_PACKNUM=6、SDK_LUT_LOADED=0x3ce24b9a、
    SDK_LUT_SRC=0x20006）；Kodak 包+look 画面变化，关闭恢复，重复刷新正常。
- fl4 ko 5/5 站点成功；SDK_LUT_READY=0x10000、SDK_BULB14_READY=0x10000、
  SDK_STAPLE_READY=0x10000。
- BULB14：开/关正常（SDK_BULB14_SET=0x1/0x0），已关回。
- STAPLE：开启后 AF-C 主体跟踪正常，SDK_STAPLE_SET=0x1/0x0、SDK_STAPLE_HITS=0xd26，
  已关回。
- 其余扩展功能的源码已编入；未逐项进行新的人工验收（双显/回放焦点等沿用原仓库
  已验证功能，本次未被改动）。
- 自组构建仍未使用完整 P5 树；依赖的 A7R3A offsets 现在都在 local/modules 中。

## 5. 交付

- `a7r3a-expanded-menu-work/dist/A7R3A-Expanded-Menu-DisplayCal.zip`
- 最终 `.so`：`dist/A7R3A-expanded-menu-display-cal.so`（sha256 3a9f3bda...）
- `dist/A7R3A-expanded-menu-display-cal.patch`
- 最终验收日志：`a7r3/work/r3a-inject/addon-full-lut-staple-bulb.log`
- 旧校色验收日志：`a7r3/work/r3a-inject/addon-dcal-full-test.log`
