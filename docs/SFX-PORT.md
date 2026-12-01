# A7R3A 音效（shutter_sfx）移植进展

## 1. 新增库（只读拉取）

- `/usr/lib/libBizFw.so`：317,848 B
- `/usr/lib/libInfraFsys.so`：411,504 B

## 2. 好消息：libBizFw / libInfraFsys 代码未变

逐个函数字节匹配 R3 3.10：

- libBizFw：AdfCh / DataflowInfraCh / DmmCh / AvbbcPhycMem 全部 **0x 偏移不变**；
- libInfraFsys：PrFILE2/exFAT、TNTFS 相关函数全部 **偏移不变**。

所以 `a7r3_shutter_sfx.c` 的 BIZ_* / FSYS_* 常量可以原样保留。

## 3. libObj GOT 映射

| 项 | R3 | A7R3A |
|---|---|---|
| ObjMsg::GetMessageId GOT | 0x121C040 | **0x121C158** |
| ObjMsg::GetParam GOT | 0x121B470 | **0x121B588** |
| Backup_read GOT | 0x121C0C0 | **0x121C1D8** |

已 patch 到 `a7r3_shutter_sfx.c`，commit `63f4895`。

## 4. 唯一未解决：RECCNT_PARSE_SLOT/REAL

- R3 slot `0x120615C` 的内容是 `0x8640FD`（parse 函数）；
- A7R3A 的 table 布局重排，`0x120615C` 附近不是同样的表；
- 字节搜索 R3 函数无精确命中；
- 用指令序列相似度扫描 A7R3A table，候选：
  - `0x12061F4 -> 0x8668C1`（score 10，未验证）
- 安装代码会先校验 `*slot == base + real`，**如果不对会安全返回 -1**，不会强写。

## 5. 探针构建

`build/demo_a7r3a_sfx.so`：95,728 B，仅 sys+input+shutter_sfx，不含 tab7/touch。
已尝试注入，但本轮 bridge 出现 chmod/PID 读取抖动，未完成有效测试。

## 6. 下一步

1. 用运行时/候选表定位 `RECCNT_PARSE_SLOT` 与 real；
2. 注入 sfx 探针，确认 `SDK_SFX_INSTALL_OK`；
3. 再移植 pb_focus（libmpr 变化大，需单独映射 FeaCore / PlayStillSingle / ViewSinglePb）；
4. 最后把 tab7+touch+sfx 合并验证。

相机已恢复 Mass Storage；VM 保持运行。

## 7. sfx 探针注入成功（本轮）

候选：

```
LIBOBJ_RECCNT_PARSE_SLOT 0x012061F4
LIBOBJ_RECCNT_PARSE_REAL 0x008668C1
```

注入后：

```
SDK_A7R3A_SFX_ALIVE
SDK_SFX_INSTALL_OK
SDK_SFX_BK_VOL=0x2
SDK_SFX_DRIVES=0x3
SDK_SFX_SCAN_RC=0x41000002
SDK_SFX_SCAN_RC=0x42030086
SDK_SFX_SD_CNT=0x0
```

说明：

- RECCNT slot/real 候选校验通过；
- Backup_read / ObjMsg GOT 正常；
- libBizFw / libInfraFsys 调用正常；
- SD 扫描有返回（RC 值），当前无 SD 音效文件。

## 8. pb_focus 初步映射

- `MprIf::PlayStillSingle` real：R3 `0x881889` → A7R3A **`0x8723F1`**
- ViewSinglePbToInstance：R3 `0x1F0FFD` → A7R3A **`0x1F106D`**
- FeaCore SendCallback / `s_FeaCore` / ViewSinglePb vtable slot 仍需继续映射。

## 9. 合并 tab7+touch+sfx 实测

合并版 `demo_a7r3a_all.so` 注入成功：

```
SDK_MTOUCH_HOOKS=1
SDK_TAB7_INSTALLED=1
SDK_SFX_INSTALL_OK
```

用户进入「拓展菜单」打开音效并拍照，但**没有听到声音**。

`addon.log` 中音效调用实际有返回：

```
SDK_SFX_PLAY=0x1020000   # kind=1, vol=2, rc_p=0, rc_r=0
SDK_SFX_PLAY=0x3020000   # kind=3, vol=2
SDK_SFX_PLAY=0x3040000   # kind=3, vol=4
SDK_SFX_TIMING=...
SDK_TAB7_EXEC=0x7f06     # 预览命令
```

说明：

- ADF `set_vol/path/request` 调用返回成功；
- 但日志里的播放大多是**菜单预览命令**触发；
- 实际拍照时的 RECCNT/快门触发**未能确认**；
- 因此“没声音”可能有两个方向：
  1. RECCNT parse slot 候选函数选错，拍照事件没有进入 `parse_reccnt_hook`；
  2. ADF unit/dest/path 在 A7R3A 上不同，命令成功但路由/输出不对。

## 10. 下一步

1. 给 `parse_reccnt_hook` 加计数日志，拍照确认是否触发；
2. 若不触发，继续定位正确 RECCNT slot/real；
3. 若触发，映射 A7R3A 的 ADF unit id / dest id / path；
4. pb_focus 仍待继续映射 FeaCore/ViewSinglePb。

## 11. RECCNT 调用日志版（本轮）

已在 `parse_reccnt_hook` 加日志：

```
SDK_SFX_RECCNT_CALL=<计数>
SDK_SFX_RECCNT_EN=<sfx_enabled>
SDK_SFX_RECCNT_SILENT=<silent_shutter_on>
```

构建 `demo_a7r3a_all_dbg.so`（316,416 B）并注入成功，模块状态：

```
SDK_MTOUCH_HOOKS=1
SDK_TAB7_INSTALLED=1
SDK_SFX_INSTALL_OK
```

请用户拍照后，**相机在拍照过程中复位，bridge 断开，`/tmp_bt/addon.log` 丢失**，
未能读回 `SDK_SFX_RECCNT_CALL`，因此仍无法判定：
- 是 RECCNT 未触发（候选 slot 错）；
- 还是触发了但 ADF 路由/音量不对。

## 12. 下一步

1. 在拍照前启动 host 侧**每秒轮询 `/tmp_bt/addon.log` 并落盘**的监控；
2. 再拍照；即使相机复位，也能保留最后日志；
3. 根据 `RECCNT_CALL` 判断：
   - 无增长 → 继续定位 RECCNT slot/real；
   - 有增长但无 `SDK_SFX_PLAY` → 检查 `g_sfx_enabled/g_silent_shutter_on` 与 msg id；
   - 有 PLAY 但无声 → 映射 A7R3A ADF unit/dest/path。
4. 之后再继续 pb_focus。

相机已恢复 Mass Storage；VM 保持运行；未写 Flash。

## 13. RECCNT slot/real 正确定位（静态证明）

之前候选 `0x12061F4 -> 0x8668C1` 是错的（拍照无 `SDK_SFX_RECCNT_CALL`）。

通过 R3 parse 函数特征定位 A7R3A：

- R3 `0x8640FC` 处有 `movw r6, #0x1003`（Thumb bytes `41 f2 03 06`）；
- A7R3A 同一 immediate 出现在 **0x864214**；
- 向前对齐得到 A7R3A 函数起始 **0x8641F4**（Thumb 地址 `0x8641F5`）；
- A7R3A 数据段存在指向 `0x8641F5` 的指针，位于 **0x1206274**。

因此：

```
LIBOBJ_RECCNT_PARSE_SLOT 0x01206274
LIBOBJ_RECCNT_PARSE_REAL 0x008641F5
```

已 patch/commit；在残留旧 hook 的相机上验证了 SFX install OK，但 tab7/touch 因旧 hook 冲突
`MTOUCH_HOOK_MISMATCH/TAB7_BAD_ROOT`；干净重测因 USB attach 失败未完成。

## 14. 下一步

1. 干净重启相机后注入 `demo_a7r3a_all_dbg2.so`；
2. 用 host 侧日志监控 + 拍照，确认 `SDK_SFX_RECCNT_CALL` 增长；
3. 若增长但仍无声，再映射 ADF unit/dest/path。

## 15. RECCNT 已确认触发（本轮）

host 侧日志监控 + 拍照后：

```
SDK_SFX_RECCNT_CALL=0x1
SDK_SFX_RECCNT_EN=0x0
SDK_SFX_RECCNT_SILENT=0x0
...
SDK_SFX_RECCNT_CALL=0x8
```

结论：

- 修正后的 `0x1206274 / 0x8641F5` **确实是拍照会调用的 parse 函数**；
- 但模块内部 `g_sfx_enabled=0`、`g_silent_shutter_on=0`；
- 日志里没有 `SDK_TAB7_SET=0x7f040000`，说明「拓展菜单」里的 SFX 开关没有真正传到模块；
- 同时相机当前不是静音快门模式，也会走 `g_skipped_mech_seq`；
- 所以没声音是“未启用/非静音快门”，不是 RECCNT 或 ADF 路由问题。

已构建强制 `a7r3_shutter_sfx_set_enabled(1)` 的 `demo_a7r3a_all_dbg3.so`，
但部署时 bridge timeout，未完成重测。

## 16. 强制启用版重测（本轮）

尝试注入 `demo_a7r3a_all_dbg3.so`（已强制 `a7r3_shutter_sfx_set_enabled(1)`）：

1. 首轮 preflight 时 service mode 尚未完成菜单库映射（maps 无 libObj/viewUnified2），失败；
2. 等待后重试，bridge 的 terminal 输出出现**跨命令串线**：
   - `check_tmpbt_space` 收到的是上一轮 `/proc/.../maps` 的残留文本；
   - 误判 `/tmp_bt` 不是 tmpfs，部署被安全拒绝；
3. 未发生强写/Flash 写。

根因是 bridge 的 `shell()` 在长 maps 输出后没有把 terminal 读空，下一条命令读到残留数据。
需要先对 terminal 做 drain，再发送命令。

## 17. 当前结论

- RECCNT parse 已确认正确（拍照触发 CALL=1..8）；
- 没声音是因为 `EN=0 / SILENT=0`；
- 强制启用版已构建但未完成有效注入；
- 相机已恢复 Mass Storage，VM 保持运行。

## 18. 强制启用 + 静音快门实拍：异常

- bridge 改为“解析完 end tag 后 drain”后，部署 `demo_a7r3a_all_dbg3.so` 成功；
- 模块状态：
  ```
  SDK_MTOUCH_HOOKS=1
  SDK_TAB7_INSTALLED=1
  SDK_SFX_INSTALL_OK
  SDK_SFX_EN_FORCED=1
  ```
- 用户切静音/电子快门并拍照后出现**异常/崩溃**；
- bridge 随后断开，host 监控只保留到安装阶段日志，未捕获 RECCNT/PLAY；
- 相机已复位到 Mass Storage，VM 保持运行。

初步判断：强制 `set_enabled(1)` 后走真实拍照触发，导致 ADF 播放路径在 A7R3A 上不稳定/
参数不兼容（ADF unit/dest/path 仍是 R3 值），而不是简单的“无声”。

下一步应：
1. 先映射 A7R3A 的 ADF unit/dest/path，再启用真实播放；
2. 或让 `resolve_active_sound` 先只做 no-op/静音，确认 RECCNT 触发和菜单设置不会崩；
3. 再逐项打开 set_vol/path/request。

## 19. no-op 播放测试（本轮）

已加编译开关：

```c
#ifdef A7R3A_SFX_NOOP
    a7r3_log_hex("SDK_SFX_NOOP_PLAY=", kind/vol);
    return;
#endif
```

避免真实 ADF 调用，先验证 RECCNT/菜单不会崩。
构建 `demo_a7r3a_all_noop.so`（316,280 B）。

注入时连续遇到：
- service mode 初期 maps 未加载完整；
- `sdk_show_hex` / `sdk_cflush` 上传 MD5 间歇不匹配；
- 未能完成 no-op 版有效注入。

相机已恢复 Mass Storage；VM 保持运行。
下一步先解决 bridge 传输稳定性（块校验/重传），再测 no-op。

## 20. no-op 播放实拍（本轮）

- bridge 增加“写入后远端 MD5 校验 + 最多 5 次重传”，no-op 版注入成功：
  ```
  SDK_SFX_INSTALL_OK
  SDK_SFX_EN_FORCED=1
  ```
- 用户切静音/电子快门拍照：**相机正常，无崩溃**。
- host 监控在拍照后 terminal 读超时，未能取回 `SDK_SFX_NOOP_PLAY` 文本；
- 但“no-op 正常、真实播放崩溃”的对比已经成立。

结论：之前异常不是 RECCNT/菜单/静音快门逻辑导致，而是 **真实 ADF 播放路径**
（unit/dest/path/vol 仍是 R3 值）导致。

## 21. 下一步

1. 映射 A7R3A ADF unit id / dest id / path；
2. 或者分阶段打开：只 set_vol（无 request）→ 只 set_path → 最后 request；
3. 每阶段用 no-op/真实切换对比崩溃点；
4. 声音正常后再继续 pb_focus。

相机已恢复 Mass Storage；VM 保持运行。

## 22. ADF 常量核对 + 分阶段版本（本轮）

在 A7R3A libs 中搜索：

- `0x0058003F`：A7R3A `libObj.so` / `libBizFw.so` 都存在（R3 相同位置附近）；
- `0x00070817`：A7R3A `libObj.so` 存在；
- 说明 ADF dest/unit type 常量大概率未变。

已构建分阶段版本（编译开关 `A7R3A_SFX_STAGE`）：

- stage1：只 `set_vol`，不 path/request；
- stage2：`set_vol + set_path`；
- stage3：完整路径。

`demo_a7r3a_all_stage1.so` 已构建（315,540 B）。
注入时 bridge terminal 超时（`pidof im.elf` 无响应），未完成 stage1 实拍测试。
相机已恢复 Mass Storage；VM 保持运行。

## 23. stage1（只 set_vol）实拍

- stage1 注入成功，拍照正常，**无崩溃**；
- host 监控日志：
  ```
  SDK_SFX_RECCNT_CALL=0x1..0x8
  SDK_SFX_RECCNT_EN=0x1
  SDK_SFX_RECCNT_SILENT=0x0
  ```
- 没有出现 `SDK_SFX_STAGE1_VOL`：因为 `g_silent_shutter_on=0`，
  `parse_reccnt_hook` 仍走 `g_skipped_mech_seq`，没有进入 `play_current_sound`。

结论：

- `set_vol` 即使没执行，也没导致崩溃；
- 当前阻塞点变成 **静音快门状态没有识别为 1**：
  - 可能相机未真正切到静音快门；
  - 或 A7R3A 的 SilentShutter 备份 ID/状态字段与 R3 不同，`refresh_eshutter_state()` 读错。

## 24. 下一步

1. 先确认/强制 `g_silent_shutter_on=1`（加测试宏）；
2. 再走 stage1 → stage2 → stage3，定位 ADF 崩溃点；
3. 同时修正 A7R3A SilentShutter 备份 ID/状态读取。

相机仍在 service mode，stage1 模块在线；VM 保持运行；未写 Flash。

## 25. 强制静音 + 文件分阶段版本

新增：

- `A7R3A_SFX_FORCE_SILENT`：parse hook 强制走 silent 分支；
- 文件门控：
  - `/tmp_bt/sfx_stage1` → 只 `set_vol`；
  - `/tmp_bt/sfx_stage2` → `set_vol + set_path`；
  - 无文件 → 完整 request。

构建 `demo_a7r3a_all_stagefile.so`（317,012 B）。
第二次注入时 bridge terminal 再次超时（`pidof` 无响应），未完成部署。
相机已恢复 Mass Storage；VM 保持运行。

## 26. stagefile 部署重试（本轮）

- 相机/VM 重新 attach 后，bridge terminal 在 `pidof im.elf` 处持续超时；
- host 侧已加 3 次 sh 重试，仍无法让 terminal 恢复；
- stagefile 版本未部署；
- 相机已恢复 Mass Storage，VM 保持运行。

当前判断：多次 service 切换后，相机 service terminal 会进入无响应状态；
需要每次 **相机断电/重启** 后重新进入 service mode，而不是仅 VM 重新 attach。

## 27. 相机断电重启后仍无法进入可用 terminal

- 用户已断电重启相机；
- 重新 attach 到 VM，bridge 启动，`setTerminalEnable` 无异常；
- 但 `echo TEST` / `pidof im.elf` 均超时，Service Terminal 完全无响应；
- 相机已恢复 Mass Storage；VM 保持运行。

说明当前不是脚本/模块问题，而是相机 service 模式终端本身没有起来。
下一步需要用户确认相机屏幕状态，或再次断电后先正常开机、再重新进入 service mode。

## 28. stage1 gate 实拍成功（本轮）

创建 `/tmp_bt/sfx_stage1` 后，静音拍照：

- 相机正常，**无崩溃**；
- 通过 `CAM.readFile` 绕过 terminal 读取日志，得到：

```
SDK_SFX_FILE_STAGE1_VOL=0x0
SDK_SFX_FILE_STAGE1_VOL=0x0
...
```

说明：

- 强制 silent 分支生效；
- `adf_set_vol` 返回 0（成功）；
- 仅 set_vol 不会崩溃；
- 本轮 terminal 再次卡住，但 CAM 文件读取仍可用。

## 29. 下一步

1. 需要删除 `/tmp_bt/sfx_stage1`、创建 `/tmp_bt/sfx_stage2`；
   - 当前 bridge 没有 delete op，terminal 也卡住；
   - 下一步给 bridge 加 `delete` 操作，或改成 stage2 优先检查；
2. 再静音拍照，确认 `SDK_SFX_FILE_STAGE2_VOL/PATH` 且不崩；
3. 最后无 gate 走完整 request，定位崩溃点。

## 30. stage2 gate 切换尝试

- 已给 bridge 增加 `op=delete`（CAM.deleteFile）；
- 尝试在相机当前 service session 中删除 `/tmp_bt/sfx_stage1`、创建 `/tmp_bt/sfx_stage2`；
- 新 bridge 启动后 `CAM.deleteFile/writeFile` 均返回 `GenericUsbException`；
- 说明拍照后相机 service 文件控制会话也已失效，不只是 terminal。

相机已恢复 Mass Storage；VM 保持运行。
下一步需要再次断电重启相机，进入 service 后直接创建 stage2（不拍照）再测。

## 31. stage2 / stage3 / direct 结果

- stage2（set_vol + set_path）：
  ```
  SDK_SFX_FILE_STAGE2_VOL=0x0
  SDK_SFX_FILE_STAGE2_PATH=0x0
  ```
  拍照正常，**无崩溃**。

- stage3（完整 request）：
  ```
  SDK_SFX_PLAY=0x3020000 / 0x1020000
  ```
  无崩溃，但仍**没有声音**；用户把相机音量调大后仍无声。

- direct 模式（直接 set_vol → set_path(3) → request）：
  ```
  SDK_SFX_DIRECT=0x0
  ```
  返回 0，仍无声音。

结论：

- ADF 调用全部成功、无崩溃；
- `0x0058003F` / `0x00070817` 在 A7R3A 库中存在，常量大概率未错；
- 无声更可能是 **ADF 输出单元/路径/音量路由** 与 R3 不同，或该 AdfCh 实例没有接到扬声器输出。

## 32. 下一步

1. 从 A7R3A 原生音频代码找 AdfCh 的 unit/path/dest 使用方式；
2. 或试验不同 path（0/1/2/3）与音量；
3. 确认 AdfCh 是否需要额外的 output pin/mute 设置；
4. 声音解决后再继续 pb_focus。

## 33. ADF path/volume sweep（本轮）

已构建 `demo_a7r3a_all_paths.so`：

- direct 模式 gate 下：
  - `/tmp_bt/sfx_path0..2` 选择 path 0/1/2，默认 3；
  - 音量强制最大 7；
- 目标：遍历 path/volume，查找能出声的组合。

部署时 bridge 再次出现间歇超时：
- service mode 初期 maps 缺 lib；
- `df -k /tmp_bt` 命令超时；
- 未完成 sweep 注入。

相机已恢复 Mass Storage；VM 保持运行。

## 34. 已知结论

- stage1/stage2/full request/direct 都不会崩溃（之前的崩溃不再复现）；
- 但无论 df_snd_async 还是 direct request，ADF 调用都返回 0，仍无声音；
- 需要继续找 A7R3A 原生 AdfCh 的 unit/path/dest 或 output pin 配置。

## 35. 原生 AdfCh 线索核对

在 A7R3A `libObj.so` 中找到含 `0x00070817` 的代码附近：

- `0x29513x` 处调用 `BizPrintf`（日志），参数 `r0=0x2b` 是日志类别，不是 AdfCh unit；
- 因此不能把 `0x2b/0x70817` 当作已验证的 AdfCh 配置。

下一步需要定位真正的 `AdfCh` 构造/SetPath/Request 调用点（PLT 或对象初始化），
而不是继续猜常量。

当前相机 Mass Storage，VM 保持运行。

## 36. A7R3A AdfCh PLT 映射（本轮）

已从 A7R3A libObj.so 的 `.plt` 反解出 AdfCh 相关调用桩：

```
AdfCh ctor           0x1021E8  _ZN17OBJAVBBCBASECLASS5AdfChC1Et
SysSetVolume         0x101964  _ZN17OBJAVBBCBASECLASS5AdfCh12SysSetVolumeEhh
PrcSetPath           0x103808  _ZN5AVBIZ8UNIVERSE5AdfCh10PrcSetPathEjhhb
PrcSetAudioOutpinMute 0x10100C _ZN5AVBIZ8UNIVERSE5AdfCh21PrcSetAudioOutpinMuteEjhb
PrcGetFunc           0x0FC5F4  _ZN5AVBIZ8UNIVERSE5AdfCh10PrcGetFuncEjb
```

但扫描 libObj 的 BL/BLX 调用点，没有找到直接调用这些桩的位置，
说明原生 AdfCh 对象很可能：
- 在别的模块构造；
- 或通过虚函数/间接指针调用，而非直接 PLT 调用。

下一步需要从运行时对象/其他模块继续，而不是只看 libObj 直接调用。

## 37. 原生 PrcSetPath / PrcSetAudioOutpinMute 尝试（本轮）

发现 A7R3A libBizFw 与 R3 相同偏移处有原生封装：

```
OBJAVBBCBASECLASS::AdfCh::PrcSetPath(uint8)             0x3A9F9
OBJAVBBCBASECLASS::AdfCh::PrcSetAudioOutpinMute(uint8)  0x3AB05
OBJAVBBCBASECLASS::AdfCh::SysSetVolume(uint8,uint8)     0x3B62D
```

已在 direct 路径中增加：

- `PrcSetPath(ch, path)`
- `PrcSetAudioOutpinMute(ch, 0)`（解除输出静音）

并构建 `demo_a7r3a_all_prc.so`（318,764 B）。

注入时 bridge terminal 再次超时（`pidof`/`echo` 均无响应），未完成部署测试。
相机已恢复 Mass Storage；VM 保持运行。

## 38. 原生 PrcSetPath + unmute + path sweep 结果（本轮）

日志：

```
SDK_SFX_PRC_PATH=0x0
SDK_SFX_PRC_MUTE=0x0
SDK_SFX_DIRECT=0x0
```

- `PrcSetPath` 返回 0；
- `PrcSetAudioOutpinMute(0)` 返回 0；
- path 0/1/2/3 全部测试，仍**没有声音**；
- 相机全程正常，无崩溃。

结论：不是路径/静音参数，而是 **AdfCh 实例没有接入系统音频输出图**。
libObj 中还存在 `Uc::SetAdfCh(AdfCh*)` 这类注册接口，下一步应确认是否需要把
新建的 AdfCh 注册到 Uc/输出路由，或直接复用系统已有 AdfCh。

## 39. 原生 AdfCh 初始化反解（本轮）

在 A7R3A libObj 中找到原生 AdfCh 构造/注册代码：

- `0x29C8FE` / `0x29CF9A`：
  ```
  movs r1, #0x2b
  blx AdfCh::AdfCh(uint16)
  ```
  → 原生确实使用 **unit 0x2B**，与模块一致。
- 紧接着调用 `SysSetVolume(ch, r6, r5)`；参数不是模块当前的 (vol, kind)，需继续确认语义。
- `0x1AEC9E`：
  ```
  blx Uc::SetAdfCh(Uc*, AdfCh*)
  ...
  blx Uc::SetRsrcAcsr(0x2B / 0xAB / 0xD6 / 0x11C, ...)
  ```
  → 原生 AdfCh 会注册到 `Uc` 音频图，并注册多个资源访问器。

结论：模块 new 出来的 AdfCh 没有注册到 Uc/资源图，所以 set/path/request 都成功但无输出。
下一步必须找到 Uc 单例或复用系统已注册的 AdfCh。

## 40. path 全无声

path 0/1/2/3 + PrcSetPath + unmute 全部返回 0，但仍无声，进一步支持“未接入 Uc 输出图”的判断。

## 41. Uc 注册与原生音效接口

- 原生音频初始化调用：
  ```
  Uc::SetAdfCh(Uc*, AdfCh*)
  Uc::SetRsrcAcsr(0x2B / 0xAB / 0xD6 / 0x11C, ...)
  ```
- 模块当前只 new AdfCh，没有 Uc 注册；
- libObj 中还存在原生音效对象接口：
  ```
  ObjSystemSound_Create   0x291D31
  ObjSystemSound_Destroy  0x291D61
  LkmBeepIF::Create       0x3E0E5D
  LkmBeepIF::ModelExecute 0x3E0EB9
  ```
  可作为“不经过自建 AdfCh”的替代方案。

下一步二选一：
1. 找到 Uc 单例并注册 AdfCh；
2. 或改用 ObjSystemSound/LkmBeepIF 原生提示音接口。

## 42. AdfCh 运行时定位线索

A7R3A libBizFw 导出的 AdfCh vtable：

```
_ZTVN17OBJAVBBCBASECLASS5AdfChE = 0x53A00
```

AdfCh 构造：

- 对象偏移 0x00 = `vtable + 8`（即 `0x53A08`）；
- 对象偏移 **0x24** = `uint16 unit`。

因此可以在运行时扫描可读内存：

1. 查找 `[obj+0] == biz_base + 0x53A08`；
2. 检查 `[obj+0x24] == 0x2B`；
3. 找到的即为原生/系统 AdfCh 实例，可尝试直接复用其 set_path/request。

下一步实现这个扫描，先打印候选，不直接调用；确认安全后再用它播放。

## 43. 复用原生 AdfCh 结果

扫描到两个 unit=0x2B 的 AdfCh：

```
0x27AF7858
0x28749A58
```

分别试用（set_vol / set_path / PrcSetPath / unmute / request）均：

- 返回成功；
- 相机正常；
- **仍然无声**。

结论：仅复用 AdfCh 对象不足，问题在 Uc 输出图/资源路由或更底层的音频输出静音。
下一步应找 Uc 单例完成注册，或使用 ObjSystemSound/LkmBeepIF 原生提示音接口。

## 44. Uc 候选扫描探针（本轮）

新增只读扫描：

- 先定位 native AdfCh；
- 在可读内存中查找指向该 AdfCh 的指针；
- 对每个命中点向前回溯，找到位于 libObj 数据段的 vtable 指针，作为 Uc 候选基址；
- 只记录：
  ```
  SDK_SFX_UC_PTR=<指向AdfCh的位置>
  SDK_SFX_UC_BASE=<候选Uc基址>
  ```
- 不调用 SetAdfCh，避免风险。

门控：`/tmp_bt/sfx_uc_scan`。

构建：`build/demo_a7r3a_native_style_ucscan.so`（395,772 B）。

部署时相机 service 会话已失效；相机已恢复 Mass Storage，待下次连接后运行扫描。

## 45. Uc 扫描结果（实机）

门控 `/tmp_bt/sfx_uc_scan`，打开 MD3 触发 prewarm 后：

```
SDK_SFX_ADFCH_CAND=0x27DB6F18
SDK_SFX_ADFCH_UNIT=0x2B
SDK_SFX_ADFCH_CAND=0x29023118
SDK_SFX_ADFCH_FOUND=0x2

SDK_SFX_UC_PTR=0x27762C5C
SDK_SFX_UC_PTR=0x2906B9C8
SDK_SFX_UC_PTR=0x29396B90
SDK_SFX_UC_BASE=0x0 (x3)
```

说明：

- 系统存在 2 个 unit=0x2B 的 native AdfCh；
- 内存中有 3 处指向这些 AdfCh 的引用；
- 但向前回溯 0x300/0x800 未找到 libObj/libBizFw 数据段 vtable 指针，
  所以候选 Uc 基址仍为 0。

下一步：

1. 在这 3 个 UC_PTR 附近 dump 前后 0x80 字节，人工识别对象起点/vtable；
2. 或直接以 UC_PTR 所在对象为 Uc，尝试 SetAdfCh 注册；
3. 注册后再实拍验证。

相机已恢复 Mass Storage；VM 保持运行。

## 46. ucscan2 实机结果

干净注入 `demo_a7r3a_native_style_ucscan2.so`，创建 `/tmp_bt/sfx_uc_scan`，
打开 MD3 切换音效/音量触发 prewarm。

日志：

```
SDK_SFX_ADFCH_CAND=0x27B73198
SDK_SFX_ADFCH_UNIT=0x2B
SDK_SFX_ADFCH_FOUND=0x1
```

没有出现 `SDK_SFX_UC_PTR`。

对比第一次扫描（找到 2 个 AdfCh + 3 个引用）：

- Uc/AdfCh 引用只在特定音频/菜单活动状态下存在；
- 干净状态下扫描过早，系统中尚未建立指向 AdfCh 的 Uc 成员引用。

下一步：

1. 在打开 MD3 / 音频预览后**重复触发扫描**（多次切换音量/音效），
   或让 worker 定时执行扫描，捕获引用存在的时刻；
2. 同时 dump AdfCh 对象前后 0x80 字节，找 Uc 反向指针；
3. 确认 Uc 后再调用 `Uc::SetAdfCh`。

## 47. Uc 候选基址实机命中

打开 MD3 反复切换音量/音效后，周期扫描抓到：

```
ADF=0x27B73198
UC_PTR=0x275D4C5C  UC_BASE=0x275D4C44  OFF=0x18
UC_PTR=0x275D4CA4  UC_BASE=0x275D4C44  OFF=0x60

ADF=0x28357558
UC_PTR=0x289ADD5C  UC_BASE=0x289ADD50  OFF=0x0C

ADF=0x28D065D8
UC_PTR=0x29286D60  UC_BASE=0x29286D50  OFF=0x10
```

说明找到了 3 个可能的 Uc/容器对象：

- `0x275D4C44`（内含 2 个 AdfCh 引用）
- `0x289ADD50`
- `0x29286D50`

## 48. Uc::SetAdfCh 注册探针

已实现 gated 注册：

- 门控 `/tmp_bt/sfx_uc_reg`；
- 从 `g_obj_base + 0x121CA9C` 读取 `Uc::SetAdfCh` 实际函数指针；
- 调用 `SetAdfCh(g_uc_candidate, g_adf_ch)`；
- 日志：
  ```
  SDK_SFX_UC_REG_UC
  SDK_SFX_UC_REG_FN
  SDK_SFX_UC_REG_OK
  ```

构建 `build/demo_a7r3a_native_style_ucreg.so`（399,736 B）。

部署时相机 service maps 再次丢失，未完成注册实机测试；
相机已恢复 Mass Storage，VM 保持运行。

## 49. Uc SetAdfCh 注册成功，但仍无声

实机门控 `/tmp_bt/sfx_uc_scan` + `/tmp_bt/sfx_uc_reg`：

```
SDK_SFX_UC_REG_UC=0x275D4C44
SDK_SFX_UC_REG_FN=0x47FFD8D
SDK_SFX_UC_REG_OK=0x1
```

- 相机正常，无崩溃；
- 用户静音快门实拍：仍无声。

可能原因：

1. 拍摄时 SFX 开关/静音状态未真正启用（日志未取回）；
2. 注册了 AdfCh，但 Uc 缺少对应的 Uc::SetRsrcAcsr 资源访问器；
3. 候选 0x275D4C44 不是真正 Uc 对象（只是包含 AdfCh 引用的容器）；
4. Uc 输出 pin/静音状态未解除。

下一步：

1. 重连后先读 `SDK_SFX_RECCNT_EN/SILENT` 与 `SDK_SFX_PLAY`，确认是否真的触发；
2. 确保 MD3 第1页第5项「启用自定义快门音效」为开；
3. 若 RECCNT 触发且有 PLAY，则检查 Uc::SetRsrcAcsr 与输出静音；
4. 否则继续修正触发/静音检测。

相机已恢复 Mass Storage；VM 保持运行。

## 50. Uc 注册后实拍崩溃

按步骤：

1. 干净注入 ucreg；
2. 打开 MD3 确认音效开启；
3. 切静音/电子快门拍照。

结果：**相机崩溃**，需拔电池重启。

说明：

- `Uc::SetAdfCh(0x275D4C44, g_adf_ch)` 虽然返回正常；
- 但该候选很可能不是真正的 Uc，或自建 AdfCh 缺少 Uc 资源访问器；
- 拍照时音频图访问无效对象，导致崩溃。

结论：**当前 Uc 注册方案不安全，禁止默认启用**。
注册仍只由 `/tmp_bt/sfx_uc_reg` gate 控制。

下一步：

1. 先用安全方式验证 0x275D4C44 是否为 Uc（vtable/资源访问器/对象布局）；
2. 或改走原生 ObjSystemSound/LkmBeepIF 提示音路径；
3. 不再对未验证候选调用 SetAdfCh。

相机已重启并恢复 Mass Storage；VM 保持运行。

## 51. 只读校验：候选并非真正 Uc

`/tmp_bt/sfx_uc_verify` 触发后 dump 候选 `0x2791AC28`：

- 偏移 0x00 的“vtable”= `0x27EFA958`，不在 libObj/libBiz；
- 偏移 0x20 起出现 ASCII 文本：
  ```
  0x2D722030 0x30207078 0x30303030 ...
  ```
- 整体更像堆上的日志/字符串缓冲区，而不是 C++ 对象。

结论：

- 之前用“向后找 libObj/libBiz 指针 + AdfCh 引用”推断出的 base 不可靠；
- 注册 `0x275D4C44` 等候选不是真正 Uc，拍照崩溃的原因得到解释；
- **Guessed Uc 注册方案废弃**。

下一步：

1. 不再用该启发式调用 SetAdfCh；
2. 改为定位真正的 Uc 单例：
   - 从 `Uc::SetAdfCh` 的原生调用点反向追踪 `r0`；
   - 或扫描真实 Uc vtable/对象布局；
3. 或改用 ObjSystemSound/LkmBeepIF 原生提示音路径验证输出；
4. MD3 单列 10 项回归仍待做。

## 52. Uc vtable 扫描结果：不是 Uc

用静态候选 vtable `g_obj_base + 0x11CC0B0` 在运行时扫描，命中：

```
SDK_SFX_UCV2_OBJ=0x28CF8C5C
SDK_SFX_UCV2_OBJ=0x28CF8C64
```

dump 显示：

- 偏移 0x00/0x08 有 `0x6F960B0` vtable；
- 偏移 0x4C 起是 ASCII 文本：
  ```
  0x702D7772 0x66613832 0x30303062 ...
  ```
- 对象整体更像日志/字符串缓冲区，而不是音频 Uc。

结论：

- `0x11CC0B0` 也不是 Uc vtable；
- 之前从函数指针表推断 Uc 的路径同样不可靠；
- `Uc::SetAdfCh` 只有一个静态调用点（0x1AEC9E，位于某个大构造函数内），
  但无法从该表稳定推出 Uc 单例。

## 53. Uc 方案结论

当前已确认：

- 自建 AdfCh 的 set/path/request 全部成功但无输出；
- 注册候选 Uc 会导致拍照崩溃；
- 通过“对象引用/函数表 vtable”推断 Uc 均失败。

在不进一步逆向 Uc 构造函数调用者/全局单例的情况下，继续猜地址风险过高。
建议：

1. 暂缓自定义 WAV 的 Uc 注册；
2. 改用原生 `ObjSystemSound` / `LkmBeepIF` 提示音路径，先验证音频输出；
3. 或后续专门针对 `0x1AEC9E` 所在构造函数的调用者做静态追踪。

相机当前 service mode，ucvptr 模块在线；VM 保持运行。

## 54. Uc 构造函数调用者追踪（本轮）

静态：

- 全 libObj 扫描 `BL/BLX` 到 `Uc::SetAdfCh` PLT 桩 `0x103BAC`；
- 仅 1 个调用点：`0x1AEC9E`；
- 该调用位于一个大型构造函数内部（附近代码会设置 vtable、初始化大量子对象）；
- 候选函数起点包括 `0x1AD9A2` / `0x1AE554`，仍需确认。

函数指针表 `0x11CC0B0`：

```
0x11CC0B0: 0x00000000
0x11CC0B4: 0x11D40A0
0x11CC0B8: 0x1AE555
0x11CC0BC: 0x1AE925
0x11CC0C0: 0x1AE461
0x11CC0C4: 0x1AE345
0x11CC0C8: 0x1AE281
```

运行时按 `g_obj_base + 0x11CC0B0` 扫描得到对象：

```
0x28CF8C5C
0x28CF8C64
```

检查对象 0x400 字节内是否包含已知 native AdfCh 指针：

- **没有** `SDK_SFX_UCV2_ADFREF`；
- 说明这两个对象不是持有 AdfCh 的 Uc（或 AdfCh 字段在更后面）。

下一步最可靠路径：

1. 从 `0x1AEC9E` 所在构造函数入口，解析其开头 `ldr r2,[pc] + add r3,pc + ldr r3,[r3,r2]`；
2. 在运行时读取该 GOT 槽，得到**真实 vtable**；
3. 用真实 vtable 扫描 Uc 单例；
4. 再验证对象内 AdfCh 字段。

相机当前 service mode，ucvptr2 模块在线；VM 运行中；无崩溃。

## 55. 真正 Uc 构造函数入口（exidx）

用 `.ARM.exidx` 的 prel31 解出包含 `0x1AEC9E` 的函数：

```
start = 0x1AE948
end   = 0x1AF0F4
```

反汇编入口：

- `0x1AE948 push.w {r4-r8,sb,sl,fp,lr}`；
- `0x1AE94C sub sp, #0xCC`；
- `0x1AE95E mov r5, r0` → r5 = Uc*；
- `0x1AE964..0x1AE972` 从 GOT 载入 vtable 并 `str [r5]`；
- 后续初始化大量子对象；
- `0x1AEC9E blx 0x103BAC`（Uc::SetAdfCh）。

GOT 槽计算（静态）：

```
r4 GOT base = 0x1AE96A + word(0x1AECDC) = 0x121A4D8
offset      = word(0x1AECE0) = 0x6FA4
vtable slot = 0x122147C
```

该槽在 `.rel.dyn` 中为 `R_ARM_RELATIVE`，文件内 addend = `0x200E`。
下一步需在运行时读 `0x122147C` 重定位后的值，得到真实 vtable，
再用真实 vtable 扫描 Uc 单例并验证 AdfCh 字段。

## 56. 真实 Uc 注册成功，音效出声！

运行时读取 vtable GOT 槽：

```
SLOT = g_obj_base + 0x122147C = 0x6FEB47C
RAW  = 0x6F9E0B0
VT   = RAW + 8 = 0x6F9E0B8
```

用该 vtable 扫描到真实 Uc 对象：

```
0x89D52A8
0x29450C9C
0x29DEDC9C
```

调用注册：

```
SDK_SFX_UC_REG_UC=0x89D52A8
SDK_SFX_UC_REG_FN=0x47FFD8D
SDK_SFX_UC_REG_OK=0x1
```

用户实测：

- 打开 MD3 第1页「启用自定义快门音效」；
- 切静音/电子快门；
- 拍照；
- **听到自定义快门音效，相机正常**。

shutter_sfx 声音问题解决。

## 57. 最终构建

`build/demo_a7r3a_final_sfx.so`（456,684 B，小卡片 MD3 + 默认 Uc 注册）

- 默认自动扫描真实 Uc 并注册；
- 禁用门控：`/tmp_bt/sfx_uc_reg_off`。

相机已恢复 Mass Storage；VM 保持运行。
