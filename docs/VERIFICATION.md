# V1.80 DisplayCal 真机验收记录

测试日期：2026-12-18 起；v2.3 LUT Detail / v2.4 App 自动恢复 / v2.4.1 LUT 细节默认值 2026-12-21（Asia/Shanghai）  
设备：ILCE-7RM3A，fw 1.00 / build `37161_01.2021032401`，service mode，im.elf PID 155。  
最终运行时：`dist/addon_lut.so`（v2.4.1，sha256 `dfef83d9…387e`，1,848,088 B）  
内核模块：`dist/a7r3_fl4_r3a.ko`（v2.3 ABI 3，34,448 B；5/5 hooks；`SDK_LUT_ABI=0x3`）。

> 结果按“用户可见验收 + 日志”记录。未经复测的项明确标为未验证，不代表代码缺失。

## 0. v2.4.4 LUT 细节新默认值（2026-12-23）

- 新默认：**Level -7 / Mode Auto / VH0 / B/W Type1 / Limit0 / Crisp0 / Hi0**；packed `0x00000200`；raw state/copyB `00f90000000000`；UI idx `(0,0,2,0,0,0,0)`。旧 `0x2210` 废止。
- 修改：addon static/reset（a7r3_lut.c）、weak getter stubs（a7r3a_stubs.c）、kernel `a7r3_lut_detail_default()`（fl4_abi.h）、kernel static `detail`（fl4.c）。B 语义 call sites 未改。
- 用户验收：LUT24 首次七项显示 **-7/自动/0/Type1/0/0/0**；改非默认（Mode 手动 / B/W Type3 / Level+7）后切到 LUT25，全部回新默认；切回 LUT24 仍为新默认。
- 轮询证据（`tests/evidence/v244-default-switch-poll.log`）：sel=0 `bits=00000200` raw native `00000002070000` ovr0；LUT24 `bits=00000200` `state=a=b=00f90000000000` ovr1 cs active1；Mode手动 `00000210`→`01f90000000000`；Type3 `00002210`→`01f90002000000`；Level+7 `0000221e`→`01070002000000`；LUT25 `00000200`→`00f90000000000`；最终 STAT `gen=11 sel=25 bits=00000200 state=a=b=00f90000000000 ovr=1 cs active=1 saved=1 reassert_fail=0`。
- 未捕获 LUT25→LUT24 的返回段（用户确认通过；随后相机重启清日志）；A→B 重置已由 24→25 证明。`reassert_fail` 全程 0。
- **未重新做 Mode=Auto 下画面 A/B**：旧 Level -7↔+7 / CS+3 证据来自 Mode=Manual；Auto 自动优化语义未再验证；本版只确认默认/落位/切换重置/CS 接管启用。
- 交叉审查：`v244-default-change-audit` 2 个只读 agent；发现 weak stubs 旧默认（已修）、Mirror/patch/docs/probe 待同步（本轮已处理）；确认 bits/state 公式与 5 个默认位置。参考 `a7r3/work/r3a-inject/` 相关记录（如有）。

## 0. v2.4.3 维护版（2026-12-21）

- 修复 `detail_reassert_fail>=16` 单向 latch：成功 apply/restore/SET 后清零；状态/ABI/CS 语义同 v2.4.2。
- 源码 `fl4_abi.h` 默认对齐 `{-7,1,0,2,0,0,0}`；修正源码重建与 v2.4.2 ko 哈希相同 `8da261c0…`。v2.4.2 full-source zip 已替换为 `fa7ea1c` 源码。
- 用户真机：重启后注入 v2.4.3（ko `e0f7a6fc…`）；LUT24 + Limit7 日志 `SDK_LUT_DETAIL_LIMIT=0x7 → SDK_LUT_DETAIL=0x72210`；关闭 `0x2210`/`SEL=0`；STAT `sel=0 ovr=0`、CS `active=0 saved=0`、`reassert_fail=0`。新 ko 需冷启动。
- 未上机验证连续 16 次失败后的 latch 恢复（需人为制造写失败）；代码级 + 编译验证。
- 证据：`tests/evidence/v243-fresh-stat.txt`、`v243-quick-check.log.gz`、`v243-inject.log.gz`。

## 0. v2.4.2 六项二级字段复验（2026-12-21，LUT Detail 落位 + 效果）

- 对象：v2.4.2c（App 2.4.2/build8、addon `56d757c3…`、ko `8da261c0…`）；LUT24、PP=关、Creative Style Sharpness=0。
- **落位（state+copyB）**：两次轮询共 400 个活跃 STAT 样本，全部 `sel=24`、`ovr=1`、`state==copyB`、`reassert_fail=0`。逐项实测（bits / state=copyB）：
  - 默认 `00002210 / 01f90002000000`；Mode 自动 `00002200 / 00f90002000000`；VH+2 `00002400 / 00f90202000000`；BW Type5 `00004400 / 00f90204000000`；Limit7 `00074400 / 00f90204070000`；Crisp7 `00774400 / 00f90204070700`；Hi4 `04774400 / 00f90204070704`；Level+7 `0477440e / 00070204070704`；Mode 手动全 max `0477441e / 01070204070704`；VH−2 全 max `0477401e / 0107fe04070704`；Limit0 全 max `0470441e / 01070204000704`；独立补测 Crisp7 `00702210 / 01f90002000700`、Hi4 `04702210 / 01f90002000704`。
  - 原始：`tests/evidence/v242-fields-poll-landing-effects.log`、`v242-fields-poll-crisp-hi.log`、`v242-fields-final-stat.txt`（最终 `bits=04702210 ... ovr=1`、`state=a=b=01f90002000704`、`reassert_fail=0`）。`copyA` 是 co-tenant 通道，不作判据（本轮多数样本也相等，但不强求）。
- **画面效果（用户 A/B，预览/JPEG 主观判断）**：Mode 自动↔手动 **明显**；V/H +2↔−2 **轻微**（方向性）；B/W Type5↔Type1 **轻微**；Limit 7↔0 **明显**；Crispening 7↔0 **明显**；Highlight 4↔0 **明显**。未做客观 MTF/频谱；V/H、B/W 幅度小；其他 LUT/PP=开/视频未测。
- 静态：6 项均经 UI→packer→state 全链；所有字段被 PP Detail packers 0x638793F8/0x638BE950（选择子 0x61/62、0x3B/3C）与 0x63B73448 读取；`0x63B69350` 与 PP Detail 无关。静态未证明进入具体边缘增强算法；效果以用户 A/B 为准。
- 审查发现：① `fl4_abi.h` 的 FD_DETAIL RESET 默认之前仍为旧 `{0,0,0,2,7,0,0}`（发布 ko 用新 `{-7,1,0,2,0,0,0}` 编译）；本轮已对齐源码，重建哈希与发布 ko 同为 `8da261c0…`（`fl4.c` 静态 detail 旧默认与发布 ko 一致，运行时被 addon SET 覆盖）。② `detail_reassert_fail>=16` 单向 latch（本轮 0，未触发）。③ 详细报告：`a7r3/work/r3a-inject/LUT-DETAIL-FIELDS-VERIFY-20261221.md` + `LUT-DETAIL-CONSUMER-AUDIT-agent59.md`。
- 本轮未改运行时行为、未发新版本；仅补验证记录与源码头默认值对齐。

## 0. v2.4.2：CS Sharpness 接管 + PP Detail 漂移回写 + 冷启动 LUT 列表（2026-12-21）

- 问题①：PP=关时创意风格 Sharpness `0x64611D5A`（+3）仍叠加 LUT Detail；用户确认 CS +3 + LUT Detail -7 仍锐、CS=0 后 -7 软/+7 锐。根因：v2.4.1 只写 PP Detail state `0x64611836..3C`/copies，未接管 CS；且 native `0x4074` 整机 apply 会重写 PP state 为旧 stock（`state=00000002070000`、`copyB=01f90002…`、`ovr=1` 过期）。
- 修复：新 ko 保存/清零 CS state + snapshot B `0x6419F262`（setter `0x63BD24C8`/packer `0x63B72818` 签名门控），关闭恢复 pre-LUT 基线；热钩子回读 PP state/copyB 与 CS，漂移重写（generation/load_busy 校验、读失败不写、上限 16、部分写回滚）；**不触碰** B+0x6E2（实测非 CS 值）。
- 问题②：冷启动首进 Tab7 时自动扫描过早返回空却置 done，页面缓存 2 项；v2.4.2 改为最多 8 次有界重试，成功才更新 NODE 计数；最终 v2.4.2c 冷启动首进第 3 页=60 项（用户确认）。
- 验收证据：
  - `v242-poll-cs-baseline3-v242a.log`：t69 CS state=03 → 选 LUT 后 CS state=00、active=1 saved=1、PP state=01f9…；关闭后 CS state=03 恢复。用户确认 -7 软/+7 锐/关闭 +3 恢复。
  - `v242-poll-final-v242c.log`：选 LUT 后 PP state 全程 01f9…/切换 Level 时 01f7…/0107…；reasserts=13、detail_reasserts=17、reassert_fail=0；关闭后 active/saved=0、CS 恢复。用户最终确认 A 首次 60 项、B -7 软/+7 锐/关闭 +3 恢复。
  - `v242-final-stat.txt` = 最终 v2.4.2c 冷启动后 STAT：`detail support=1 cs_support=1`、`cs raw state=00 … zero_writes=51 reasserts=13 … active=0`。
- 交叉审查：`v242-cs-review` 与 `v242-kernel-review`；后者对最终 19:23 版结论 **acceptable-to-ship，无剩余 P0/P1 blocker**。残余风险：极窄无锁 TOCTOU、sel0 恢复失败不热重试、COPY_A 不纳入（co-tenant）、5 个动态 CS copy-out 未逐一覆盖、CS 激活期冻结/关闭回 pre-LUT 基线、auto-scan 8 次上限、STAT 计数非原子。
- 未验证：真实 RAW/视频路径、PP=开时 CS 接管行为（PP 开→LUT 旁路保持原样）、重选/取消快照 CS 基线边界；冷启动失败那次原始日志未留存（重启清 /tmp_bt）。

## 0. v2.4.1：LUT 细节默认值 + 每次切换 LUT 重置（B 方案，2026-12-21）

- 新默认：Level -7 / Mode 手动 / V/H 0 / B/W Type3 / Limit 0 / Crispening 0 / 高亮细节 0；打包 `0x2210`，raw `01f90002000000`。
- 代码：static 初值/reset 的三项（level 7→0, mode 0→1, limit 7→0）；`a7r3_lut_select` 仅在实际全局 LUT 变化时先 `a7r3_lut_detail_reset()` 再 `push_live_apply`；同一 LUT 重选不重置；切包变 Off、SD 重扫清选中、reset-all、install 均 reset。`.ko` 不变（4b981e7f…）；addon 显式 SET，无需重启。
- 用户实测：① 选 LUT 初始七项为 -7/手动/0/Type3/0/0/0；② 改非默认后 A→B→A 均回默认；③ 同 LUT 重选保留手动；④ 同 LUT 内 Level -7↔+7 预览锐度明显变化，两张 JPEG 明显不同。
- 日志证据：`v241-b-acceptance-addon.log.gz`（11 次 reset/0x2210；中间 0x221e Level+7、0x241e Level+7/VH+2；SEL 6→a→6 等）；`v241-b-acceptance-stat.txt`（bits=00002210 level=-7 mode=1 vh=0 bw=2 limit=0 crisp=0 hi=0 ovr=1 sup=1；state & copyB=01f90002000000）。
- **copyA anomaly**：STAT 中 copyA=ffff9101000010，不等于 state/copyB；baseline copyA 也非零（`00009200000010`）。静态分析 av-cam `0x6387dae4` 会写 copyA+0x1bc..0x1c8；不声称三份拷贝相等。用户确认 state/copyB 路径下预览和 JPEG 的 Level A/B 均明显生效。
- 最终 addon11c 注入（`v241-final-addon.log.gz`/`v241-final-stat.txt`）：sel=0、SDK_LUT_DETAIL=0x2210、RESET=1。用户实测刷新 SD LUT：LUT细节恢复新默认；但 LUT 界面未显示关闭（不声称刷新会关闭 LUT）；`v241-rescan-addon.log.gz`/`v241-rescan-stat.txt`，随后重选 LUT2 时 STAT sel=2、bits=00002210。
- 交叉审查：2 个只读 agent；处理 rescan reset、kernel 决策（保持旧 ko，回退 kernel 默认源改动）、copyA 声明、App 签名/清 pycache、文档与证据。

## 0. v2.4b：LUT 风格列表只显示 2 项修复（2026-12-20）

- 用户现象：读 SD LUT 包后第 3 页「自定义 LUT 风格」只有“关闭+第一个滤镜”；选「全部」也一样；**退出第 7 类再进第 3 页后恢复 60 项**。
- 诊断日志（debug addon）：`a7r3_lut_count=61`、节点 count 更新为 61；名字 `关闭 / ZV-… / PT / NT / VV / VV2 / LL` 都非空；选「全部」时 count=61 仍只显示 2 项 → 根因是原生页面在扫描前渲染并缓存了 2 项列表。
- 修复：`tab7_mlt_update_hook` 在 Tab7 首次布局前自动 `a7r3_lut_rescan_sd_sync()` 一次；再进入第3页时目录/名称已就绪。
- 用户实测：新注入后直接进第3页→自定义 LUT 风格 **显示 60 项**；选第2个包后按包过滤正常。`addon_lutdetail10.so`（`fa458b41…`，1,847,164 B）已注入并验证；`.ko` 不变。

## 0. v2.4a：VM bridge 相机句柄失效自动恢复（2026-12-20）

- 用户 20:15 报错 `VM bridge 在运行，但相机句柄已失效/相机不在 VM 中`。不是 v2.3 回归：v2.2/v2.3 的 `app_inject.py` / `VM-Bridge` 字节相同；`.so/.ko` 无 USB reset。
- 证据：VM dmesg 11:37:25 `054c:0336` → 11:45:19 USB disconnect → 20:13–20:15 host `0d99`；旧 bridge 存活；手动 attach + 重启后同一份 v2.3 detect OK；host 0d99 + VM 无 Sony + 旧 bridge 复现原 traceback。
- 修复（App v2.4，代码审查后修订）：`--recover` 仅手动动作；按 host IP / `A7R3_VM_NAME` 找 Parallels VM（不猜唯一 VM）；`prlsrvctl usb list` 枚举后才 attach（无硬编码 fallback；其他 VM 占用则中止）；guest `lsusb` 精确 `054c:(0d99|0336|02a9)`；`prlctl exec` 预检 listener cmdline/脚本/python 后才杀旧 bridge（预检失败不杀）；原 cwd 重启；最多 2 轮；错误分 `connect`/`operation`；Swift 仅 connect 清状态，poll 退避 15s，成功 detect 后暂缓 poll 10s 避免 auto-inject 被抢 busy。
- 实测（最终修订版）：用户重启相机后 VM 0d99 + stale bridge → `--detect --recover` 自动重启 bridge → `im.elf PID=155`（`v24-auto-recovery-final.log.gz`）；`--inject --recover` RC0、`a7r3_fl4` 已加载、`SDK_TAB7_INSTALLED=1`、`SDK_LUT_ABI=3`、`SDK_LUT_READY=0x10000`（`v24-final-inject.log.gz` / `v24-fl4-after-recover.txt`）。
- 独立 live acceptance（审查前构建）：host 0d99 stale bridge 自动 attach + 重启，7.07s PASS；`v24-independent-step*.txt`。原场景（审查前构建）约 5s；bridge 被 kill 2 轮约 19s（会话观察）。
- 交叉审查：3 agents；代码/发布审查的 P1（预检先于杀旧 bridge、去 fallback、错误分型、env 名、poll 竞态）已在最终版修订；最终版实测 VM 0d99 stale bridge 恢复 + 注入。host 0d99 attach 的最终去 fallback 版本未再次单独 detach 复测；UTM 未测。

## 0. v2.4：VM bridge 相机句柄失效自动恢复（2026-12-20）

- 用户 20:15 报错 `VM bridge 在运行，但相机句柄已失效/相机不在 VM 中`。不是 v2.3 回归：v2.2/v2.3 的 `app_inject.py` (2458cf7a…)、`VM-Bridge` (b96a0e69…) 字节相同；`.so/.ko` 无 USB reset。
- 证据：VM dmesg 11:37:25 `054c:0336` → 11:45:19 USB disconnect → 20:13–20:15 host `0d99`（20:14:33 hardware connection lost）；旧 bridge PID 41904 存活；20:21 手动 attach + 重启后同一份 v2.3 detect OK。复现：camera host 0d99 + VM 无 Sony + 旧 bridge → 原 traceback；attach 到 VM 不重启 bridge 仍报错；重启 bridge 后成功。
- 修复（App v2.4，仅 app_inject/Swift/README）：`--recover` 用于手动「检测 VM/一键注入/卸载」；3s poll 不带。自动：按 host IP 找 Parallels VM → `prlsrvctl usb list -j` 找 present Sony → `prlctl set --device-connect`（其他 VM 已占用则中止）→ guest `lsusb` → 校验 9999 listener 是 bridge 后重启 → wait `BRIDGE_READY` → ping；最多 2 轮；失败带原始错误与手动指引。Swift 出错清 `connected`/`didAutoInject`、轮询退避 15s；编译/签名 v2.4 (2.4/6)。
- 实测：
  - 原场景（camera 0d99 on host + stale bridge）：`--detect --recover` 自动 `attach 'ILCE-7RM3A' 成功` → 重启 bridge → `im.elf PID=155`，约 5s；`v24-auto-recovery.log`。
  - 普通 poll 路径（不带 `--recover`）：仍旧错误，VM 无 Sony；显式 `--recover` 才恢复（确认不会 3s 循环 attach）。
  - bridge 被 kill（camera 在 VM）：2 轮恢复约 19s。
  - 恢复后 `--inject --recover` RC0；相机 `/proc/modules` 有 `a7r3_fl4`；`SDK_TAB7_INSTALLED=1`、`SDK_LUT_ABI=3`、`SDK_LUT_READY=0x10000`；`v24-inject-after-recover.log.gz`。
  - 健康连接 detect 不触发恢复。
- 边界：仅 Parallels（`prlctl/prlsrvctl`，Desktop 20.2.2 实测）；UTM 未测/手动；attach 不持久；不自动重启 VM；不自动重载 RAM addon（检测成功后自动注入路径重载）；Swift 输出仍缓冲，恢复步骤不会实时滚动。

## 0. v2.3：LUT 细节 / PP Detail 移植（2026-12-20）

- 多智能体逆向定位：PP Detail 写入函数 `0x63bd1d40`（request +0x20..0x26 → av-cam state +0x1be..0x1c4）；状态 `0x64611836..3c`（顺序 Mode,Level,VH,BW,Limit,Crisp,Hi）；候选消费者打包器 `0x638793f8`（selector 0x61/0x62）与 `0x638be950`（0x3b..0x3e），拷贝块 `0x64326d70+0x1be`、`0x64334bb0+0x1be`。**YDET 是亮度检测/测光窗口，不是 Detail。**
- 新增 ABI v3：`FD_DETAIL=0x7E61`；7 字段 4-bit 打包；`A7r3LiveSnapshot.detail`；用户态 setters 下发；选中 LUT 时写状态+拷贝，关闭恢复。
- 界面：浮窗 8 行「LUT细节」→7 行 DETAIL；原生第 7 类第 3 页独立「LUT细节」两级（4+3 项）；新增中文字模无溢出。
- 审查修订（b450391）：状态基线每次关闭后重置/重取样；基线读取失败不写；三份写全部成功才算成功；STAT 回读 raw 状态/拷贝；writer/packer 前导字节 + 地址可读性门控（`detail support=1`）；ABI<3 UI 置灰；sel=0 恢复移入 publish 覆盖 hot/reset 路径。
- 最终修订版实测（用户确认 + 匹配 STAT）：
  - 启动/关闭基线：`sel=0`、`ovr=0`、`sup=1`；raw `state=00000002070000`、`copyA/B=00000000000000`。
  - 选 LUT 默认：`bits=00072207 level=0 mode=0 vh=0 bw=2 limit=7 crisp=0 hi=0 ovr=1 sup=1`；raw 三份 `00000002070000`。
  - 匹配 A/B（六项固定 Mode Auto/VH0/Type3/Limit7/Crisp0/Hi0）：Level +7 → `bits=0007220e` / raw 三份 `00070002070000`；只改 Level −7 → `bits=00072200` / raw 三份 `00f90002070000`；**预览锐度明显变化**；最终版回放放大两张 JPEG **明显不同**。
  - LUT 风格选「关闭」：`SDK_LUT_SEL=0x0`；`sel=0`、`ovr=0`；raw `state=00000002070000`、`copyA/B=0`（与启动基线一致），画面恢复。
  - `SDK_FAULT=` 0；无 `SDK_LUT_DETAIL_RC`；dmesg 有 1 条 `Unhandled prefetch abort: breakpoint debug exception (0x002)`（加载/注入初期；来源未定位；非 addon SDK_FAULT）。
- 证据：`tests/evidence/addon-lutdetail-effect.log.gz`、`tests/evidence/lutdetail-stat.txt`。
- 边界：固定 A7R3A fw1.00 地址 + 签名门控；直接覆写 PP Detail 状态/拷贝；六项为默认值的匹配 A/B，六项逐项 A/B 与 Mode=Auto 语义未验证；PP4/pp=1 场景未验；选 LUT 默认应用 LUT Detail 默认组；ABI<3 行置灰。

## 0. v2.2：快门音效「电子快门启用 + 机械快门(电子前帘)仍响」调查（2026-12-19）

- 用户报告配置：静音拍摄=关，电子前帘=开，SFX=电子快门启用（`SDK_SFX_MODE=0x2`）。
- 干净单实例日志（经 `/sbin/reboot -f` 清空 `/tmp_bt`）：该不触发窗口 `SDK_SFX_ESHUT_RAW=0x1` / `ESHUT=0` / `EFCS_VAL=0x1`；`SDK_SFX_MECH_SKIP=0x2`，**无** `SDK_SFX_TRIG_STATE/TRIG`。日志后段有试听产生的 `SDK_SFX_PLAY=0x3040000`（`SDK_TAB7_EXEC=0x7f06`），不是快门触发。
- 用户确认：把 SFX 设为「关闭」后仍有同样声音 → 是**机械快门本体声**；v2.2 下未复现自定义 SFX 误触发（没有 v2.1 修前同场景日志，故只声称 v2.2 下未复现）。
- v2.2 加固：触发判定前重新读取静音拍摄状态；非 2 值清旧状态；100ms 轮询；模式切换立即刷新；hook 快照 mode/es 给 worker；增加 EFCS 独立诊断（`0x0107086e`，不参与判定——EFCS 属于机械快门）。
- 实测（用户 A/B/C 均通过，自定义音可听到）：
  - 机械快门启用 + 静音关 + EFCS 开：`TRIG_STATE=0x10001` → `TRIG`/`PLAY`；
  - 电子快门启用 + 静音开：`TRIG_STATE=0x20102` → `TRIG`/`PLAY`；
  - 均启用 + 两种快门：`0x30001` / `0x30102` → `TRIG`/`PLAY`；
  - 电子快门启用 + 静音关 + EFCS 开：`MECH_SKIP`，无 TRIG；
  - EFCS 值 1↔2 独立变化，静音值 1↔2 多次；0 fault。EFCS 开/关对应的具体数值未从日志独立确认。
- 证据：`tests/evidence/addon-sfx-efcs-v22-verify.log.gz`。
- 帮助说明：`电子快门启用` 只控制自定义音效是否叠加；机械快门/电子前帘的机械声只能靠相机「静音拍摄」消除。

## 0. v2.1：SD 卡 LUT 包打不开修复（2026-12-18 23:25）

- 问题：v2.0 为了修 LUT 扫描卡死把 SD 扫描延迟；干净注入后 `g_num_looks=0`、`g_pack_num=0`，`a7r3_lut_pack_count()=1`。点 第7类→第3页→「SD 卡 LUT 包」只把 `NODE_LUT_PACK->count` 设为 1，没有自动扫描；而「LUT 风格」有空列表自动扫描。于是第一次点「SD 卡 LUT 包」打不开/只有空的“全部”。
- 修复：
  - `NODE_LUT_PACK` popup hook：`if (a7r3_lut_count() <= 1) a7r3_lut_rescan_sd_sync(); format_lut_scan_strings();`，随后再同步 `NODE_LUT_PACK->count` 与 `NODE_LUT_SEL->count`。
  - `try_load_bundle_internal()` 的 `!found` 分支把 `g_pack_sel` 归 0（防止失败扫描后残留包索引）。
- 实机验收：全新注入后（`SDK_LUT_READY=0x10000`，无 `SDK_LUT_LOADED`）**第一次**直接点第7类→第3页→「SD 卡 LUT 包」，未先点刷新/风格：日志自动出现 `SDK_LUT_DRIVES=0x3` → 6 个 `SDK_LUT_PACK=` → `SDK_LUT_LOADED=0x3ce24b9a` → `SDK_LUT_PACKNUM=0x6`，0 fault；用户确认列表能打开、选择正常。
- 证据：`tests/evidence/addon-lut-pack-fix.log.gz`。
- 备注：本次日志没有 `SDK_LUT_PACKSEL` 非 0 行（用户只确认了打开/选择），所以不声称本轮有包切换的日志行；包选择 setter 未改，v2.0 已实测过（`SDK_TAB7_SET=0x7f150004` → `SDK_LUT_PACKSEL=0x4`）。

## 1. 最终 clean-boot / App 注入链

- `SDK_PF_BAD=0x0`，`SDK_IOCTL_RC=0x1`，`SDK_TAB7_INSTALLED=0x1`。
- `SDK_DUAL_PAYLOAD_OK=0x1`、`SDK_DUAL_HOOKS=0x1`（不再出现 `SDK_DUAL_NO_PAYLOAD_BIN`）。
- App 一键注入流程已实测通过：加载 fl4 → 上传双显载荷 → dlopen 拓展菜单。
- 相关日志：`tests/evidence/addon-dualhud-final.log.gz`（双显验收）；`tests/evidence/addon-dcal-full-test.log.gz`（校色/遮罩/SFX 早期验收）；`tests/evidence/addon-full-lut-staple-bulb.log.gz`（LUT/BULB/STAPLE）。
- 所有最终日志统计：0 次 `SDK_FAULT=`。

## 2. 水平仪 + 直方图同显（双显）

- 根因：上游 `WID_HISTOGRAM=0xc96d8ddc` 是 A7R3 的值；A7R3A 实测直方图 WID 是 **`0xd9d2f364`**；另外运行时缺少 `dual_hud_payload.bin`。
- 修复：改 `WID_HISTOGRAM`；把 A7R3A UXC 生成的 2380B payload 嵌入 `.so` 作为 fallback，同时 App 上传 runtime payload。
- 验收：用户在 第7类→第1页→第2行「水平仪与直方图同显」开启，退出菜单按 DISP 到电子水平仪档，确认 **水平仪+直方图同屏**；随后关闭。
- 日志：`SDK_DUAL_PAYLOAD_OK=0x1`、`SDK_DUAL_HOOKS=0x1`、`SDK_DUAL_HUD=0x1`、`SDK_DUAL_MODE=0x4`、`SDK_DUAL_PARSE=0x2`、`SDK_DUAL_GATE1=0x2`、`SDK_DUAL_ROUTE=0x1`、无 `SDK_DUAL_ROUTE_MISMATCH`。
- 证据：`tests/evidence/addon-dualhud-final.log.gz`。

## 3. 屏幕校色

- **全零**（预设=自定义）启用：与关闭一致（用户确认）；不再偏黄绿。
- **苹果 P3**：有受控的暖/艳变化，无异常黄绿（用户确认）。
- **LCD → EVF → LCD**：自动 `MODE_CHANGE` 并分别 `APPLY_MODE=1/0` 重施（用户确认）。
- **关闭/恢复默认**：`SDK_DCAL_OFF` → 画面恢复 stock（用户确认）。
- 参数：预设、色温、色调、饱和度、对比度、伽马均触发 `SET_*` + `APPLY`；用户确认画面变化。
- 证据：`tests/evidence/addon-dcal-full-test.log.gz`、`docs/reports/FULL-PORT-DCAL-FIX.md`、`docs/reports/DISPLAY-CAL-MENU-INTEGRATION.md`。
- 关键日志：`SDK_DCAL_ON` → `SDK_DCAL_APPLY_MODE=0` → `SDK_DCAL_APPLY` → `SDK_DCAL_EQ_TARGET=1`。

### 校色根因摘要（详细见 report）

1. CCM 11-bit 系数顺序错误（A7R3A：高 11 位先，c8 在 word4 低 11 位）。
2. word4 打包越界 `out[3][0]` → UB → Clang 删掉 `g_target_ccm[4]` store → c8 丢失。
3. 1D LUT 第 33 点错误（clamp 31 仍用被变换的 v[31]）。
4. target==stock 时每 tick 重写 + 日志风暴。
5. VFP `softfp` SIGILL → soft-float + compiler_rt。

## 4. SD 卡 LUT

- 用户 SD 卡中的 6 个 `.bin` 包被加载：**60 looks**。
- 日志：`SDK_LUT_DRIVES=0x3`、`SDK_LUT_TRY_RET=0x414c003c`、`SDK_LUT_PACKNUM=0x6`、`SDK_LUT_LOADED=0x3ce24b9a`、`SDK_LUT_SRC=0x20006`。
- 用户选择 Kodak 包 + LUT：画面生效；选「关闭」恢复；重复刷新正常。
- 修复的 LUT 卡死根因：`acquire_drive()` 在 `g_fsys_get_drv()` 成功后提前 return 漏 unlock；第一次 `B:\LUT` 泄漏设备锁，第二次 `B:\ZVC` 阻塞于 pthread Mutex。
- 证据：`tests/evidence/addon-full-lut-staple-bulb.log.gz`。

## 5. SFX / 画幅遮罩 / BULB14 / STAPLE

| 功能 | 结果 | 证据 |
|---|---|---|
| SFX | 安装成功（`SDK_SFX_PM_HOOK=0x1` / `SDK_SFX_INSTALL_OK`）；用户确认内置试听有声 | 日志 + 用户确认 |
| 画幅遮罩 | `SDK_MASK_INSTALLED=0x1`；用户确认 4:3 遮幅正常 | 日志 + 用户确认 |
| BULB14 | `SDK_BULB14_SET=0x1/0x0`，开关正常，已关回 | 用户确认；未测 RAW 14-bit 文件 |
| STAPLE | `SDK_STAPLE_SET=0x1/0x0`，用户确认 AF-C 跟踪正常，`SDK_STAPLE_HITS=0xd26` | 用户确认 + 日志 |

## 6. 明确未验证 / 继承项

- **SFX SD WAV**：本次扫描 `SDK_SFX_SD_CNT=0x0`，未验证 SD WAV 播放。
- **遮罩**：仅 4:3 验收；1:1、2.35:1、半透明/纯黑/仅框线未逐项确认。
- **BULB14**：开关总线通过；没有解码验证 RAW 14-bit bit-depth。
- **STAPLE**：用户确认跟踪正常且有 hits；人脸/动物分项未量化。
- 继承 V1.80 但本轮未逐项复测：EV 拨盘屏蔽、回放焦点、回放波形、5GHz WiFi（仅 ready）、UI 60fps（仅 enabled）、Fn/手势、LUT 浮窗参数、各种重置/清理路径。
- macOS App：已在本机启动并成功连接/注入；Local Network 权限弹窗需要用户点「允许」；App 为 ad-hoc 签名，未 Apple 公证；v2.3 版本 2.3/build 5。
- 只在一台 A7R3A 上验证；其他机身/固件未验证。
