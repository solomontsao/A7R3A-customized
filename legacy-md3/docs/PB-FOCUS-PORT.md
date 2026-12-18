# A7R3A pb_focus 移植进展

## 已映射

### PlayStillSingle

- R3 real `0x881889` → A7R3A **`0x8723F1`**（符号比对）
- R3 libObj GOT `0x121B818` → A7R3A **`0x121B930`**（rel.plt 符号比对）

### ViewSinglePb（viewUnified2）

R3→A7R3A 代码整体 **+0x70**，vtable 槽整体 **+0x148**：

| 项 | R3 real | A7R3A real | R3 slot | A7R3A slot |
|---|---|---|---|---|
| DTOR1 | 0x1EAD39 | **0x1EADA9** | 0x861990 | **0x861AD8** |
| DTOR2 | 0x1EAD81 | **0x1EADF1** | 0x861994 | **0x861ADC** |
| OPEN | 0x1F5A7B | **0x1F5AEB** | 0x861A40 | **0x861B88** |
| CLOSE | 0x1F5B05 | **0x1F5B75** | 0x861A44 | **0x861B8C** |
| EXIT | 0x1F79BD | **0x1F7A2D** | 0x861A54 | **0x861B9C** |

验证：A7R3A 数据段确实存在指向这些 real 的槽，槽地址与 "+0x148" 一致。

## 未完成

- `MPR_FEACORE_PTR_OFF` / `MPR_FEACORE_VPTR_OFF` / `SendCallback` 仍未映射；
- libmpr 中 FeaCore vtable/全局指针需要进一步定位；
- `VU2_GET_DISP_TYPE_GOT/REAL`、VU2 全局偏移（cur pb base / group stat）待映射；
- 尚未构建/注入 pb_focus 探针。

## FeaCore 进一步分析（未完成）

R3 FeaCore vtable 位于 `0xA0AF20`，前 12 项是隐藏虚函数：

```
0x50C57D, 0x50C661, 0x50C2CB, 0x50C2ED,
0x50BEF9, 0x50BF0D, 0x50C361, 0x50C675(SendCallback),
0x50C311, 0x50D0C5, 0x50D6C5, 0x50F859
```

这些函数都没有导出符号；按 FeaCore 其他导出方法的偏移差尝试映射 SendCallback
（R3 0x50C675 → 猜测 0x41D1DD）时，A7R3A 字节不匹配，说明 FeaCore 代码重排，
不能简单用固定 delta。

下一步只能：
1. 通过 RTTI/typeinfo 找 FeaCore vtable；
2. 或运行时扫描 libmpr 中符合 vtable 形状的对象；
3. 或先跳过 FeaCore hook，仅用 PlaySingle/ViewSinglePb 做探针（但 EXIF/对焦数据可能不完整）。

## FeaCore RTTI/vtable 尝试（未定位）

- A7R3A libmpr 中 `"7FeaCore"` 字符串存在（file 0x1D582），但：
  - 无直接绝对指针引用；
  - `.rel.dyn` 中也没有 addend 指向该字符串；
  - 说明 RTTI/typeinfo 很可能被裁剪或采用非直接引用。
- 扫描 libmpr 数据中“连续 >=12 个代码指针”的 vtable 形状候选，
  找到 127 组，但候选的 typeinfo 头不符合标准 Itanium vtable 布局，
  无法可靠确认 FeaCore vtable。
- 结论：FeaCore vtable/global 不能靠 RTTI 稳定定位，后续需要运行时对象扫描。

## 静态映射校验探针

已新增 `src/demo_a7r3a_pbprobe.c`，只读校验：

- libObj GOT `0x121B930` 是否等于 libmpr base+`0x8723F1`；
- viewUnified2 槽：
  - `0x861AD8` / `0x861ADC`
  - `0x861B88` / `0x861B8C` / `0x861B9C`
  是否分别等于映射的 real；
- 新全局偏移 `0xA6CE74` / `0xA6E330` 是否可读。

构建 `build/demo_a7r3a_pbprobe.so`（32,852 B）。
注入时 bridge 连续出现 maps 缺失 / 上传 MD5 mismatch，未能完成探针部署。

## 运行时校验结果（成功）

`demo_a7r3a_pbprobe.so` 注入后日志：

```
SDK_PB_PLAY_GOT=0x79173f1
SDK_PB_PLAY_REAL_EXP=0x79173f1

SDK_PB_DTOR1=0x151f2da9 / EXP=0x151f2da9
SDK_PB_DTOR2=0x151f2df1 / EXP=0x151f2df1
SDK_PB_OPEN=0x151fdaeb  / EXP=0x151fdaeb
SDK_PB_CLOSE=0x151fdb75 / EXP=0x151fdb75
SDK_PB_EXIT=0x151ffa2d  / EXP=0x151ffa2d

SDK_PB_CURPB_ADDR=0x15a74e74 RW=0
SDK_PB_GRP_ADDR=0x15a76330 RW=0
```

结论：PlaySingle GOT、ViewSinglePb 5 个 real/slot、全局偏移全部运行时一致。

已更新 `a7r3_pb_focus.c` 并构建 `demo_a7r3a_pb.so`（155,268 B），
但注入时 bridge 出现 chmod/MD5/shell 变量未展开等抖动，尚未完成完整 install 探针。

## no-core 安装成功

`-DA7R3A_PB_NO_CORE` 构建 `demo_a7r3a_pb_nocore.so` 注入后：

```
SDK_A7R3A_PB_ALIVE
SDK_PB_HOOKS=0x1
SDK_PB_INSTALL_RC=0x0
```

说明：

- PlaySingle GOT 钩子安装成功；
- ViewSinglePb OPEN/CLOSE/EXIT/DTOR1/DTOR2 钩子安装成功；
- GetDispType 钩子安装成功；
- 只有 FeaCore 被跳过。

用户打开回放：相机正常，但无对焦框变化（符合预期，FeaCore 处理 EXIF）。

## FeaCore 运行时扫描

已扩展 `demo_a7r3a_pbprobe.c`，扫描 libmpr 数据中的：

```
W -> *W=P -> *P=FeaCore对象 -> vptr表12项
```

候选输出：

```
SDK_PB_CORE_CAND
SDK_PB_CORE_W
SDK_PB_CORE_P
SDK_PB_CORE_VT
SDK_PB_CORE_FOUND
```

构建 `demo_a7r3a_coreprobe.so`（36,532 B），但注入时相机 USB 会话再次复位，未完成部署。
相机已恢复 Mass Storage；VM 保持运行。

## FeaCore 扫描器运行失败

`demo_a7r3a_coreprobe.so` 注入后只输出到映射校验部分：

```
SDK_PB_GRP_RD=0x0
```

没有 `SDK_PB_CORE_CAND` 或 `SDK_PB_CORE_FOUND`，随后相机 USB 会话复位/断开。

推测：模块内使用 libc `fopen/fgets` 读取 `/proc/self/maps` 并进行大范围扫描，
在 freestanding 模块环境下不安全（stdio 依赖/阻塞/异常），导致会话崩溃。

后续应改为：
1. 使用 `a7r3_open/a7r3_read` 直接读 `/proc/self/maps`；
2. 限制扫描范围（只扫 libmpr 数据段）；
3. 先只记录少量候选，避免长时间占用。

## 安全扫描器尝试

用 `a7r3_open/a7r3_read` 解析 `/proc/self/maps`，分别尝试：

1. 只扫 libmpr readable 段：`SDK_PB_CORE_FOUND=0x0`；
2. 再扫 `[heap]/[anon]`：dlopen 成功，但随后 USB 会话复位，
   `addon.log` 无法读取，疑似扫描大范围内存导致相机 service 崩溃。

结论：FeaCore 运行时扫描风险较高，需要更严格的候选筛选（避免扫描所有 heap/anon）。

## FeaCore 全局指针定位（静态成功）

从 A7R3A `MprIfMcmd::SetCoreInstance` 反解：

- 函数实际 Thumb 地址 `0x8656A4`（符号值是 0x8656A5）；
- 代码：
  ```
  ldr r3, [pc, #0xc]   ; 0x8656B4
  ldr r2, [r3]         ; s_FeaCore 指针
  cbnz r2, ...
  str r0, [r3]
  ```
- 字面量 `0x8656B4` 的内容 = **0x00CAAE7C**，即 `s_FeaCore` 全局指针的地址。

因此 A7R3A：

```
MPR_FEACORE_PTR_OFF = 0x8656B4
```

模块逻辑：
```
pp = *(base+0x8656B4) = 0xCAAE7C
core_inst = *pp
```
即可拿到 FeaCore 对象。

已构建 `demo_a7r3a_coreprobe5.so`（31,840 B），用于读取：

```
SDK_PB_CORE_PP
SDK_PB_CORE_OBJ
SDK_PB_CORE_VT
SDK_PB_CORE_VT_OFF
SDK_PB_CORE_VT_ENTRY[0..13]
```

注入时 Parallels USB attach 界面挂起，未能部署。
相机 Mass Storage，VM 运行中。

## FeaCore 常量确认（运行时）

`demo_a7r3a_coreprobe5.so` 日志：

```
SDK_PB_MPR=0x70a5000
SDK_PB_CORE_SLOT=0x790a6b4  (base+0x8656B4)
SDK_PB_CORE_PP=0x7d4fe7c    (base+0xCAAE7C)
SDK_PB_CORE_OBJ=0xc4b9008
SDK_PB_CORE_VT=0x7a9e3d0
SDK_PB_CORE_VT_OFF=0x9f93d0
VT entries:
+0x00 0x0
+0x04 0x7a9e400
+0x08 0x75a20e5
...
+0x1c 0x75a21dd  (SendCallback)
```

因此：

```
MPR_FEACORE_PTR_OFF     = 0x8656B4
MPR_FEACORE_VPTR_OFF    = 0x9F93D0
MPR_FEACORE_SENDCB_REAL = 0x4FD1DD
```

## 完整 pb_focus 安装成功

`demo_a7r3a_pb_full.so` 注入后：

```
SDK_A7R3A_PB_ALIVE
SDK_PB_HOOKS=0x1
SDK_PB_INSTALL_RC=0x0
SDK_PB_FOCUS=0x1
SDK_PB_EN=0x1
```

FeaCore vtable、PlaySingle GOT、ViewSinglePb 钩子全部安装成功。

用户打开回放照片：相机正常，但**没有出现对焦框**；需继续检查 EXIF 回调/parse stage。

## tick 循环缺失修复

发现 `demo_a7r3a_pb.c` 之前只 install/enabled，**没有调用 `a7r3_pb_focus_tick()`**；
overlay 绘制和 `SDK_PB_CB/PARSE/STAT` 日志都在 tick 内。

已补：

```c
for (;;) {
    a7r3_pb_focus_tick(0);
    a7r3_nanosleep_ms(20u);
}
```

重新注入后：

```
SDK_PB_HOOKS=0x1
SDK_PB_INSTALL_RC=0x0
SDK_PB_FOCUS=0x1
SDK_PB_EN=0x1
SDK_PB_STAT=0x0
```

用户打开回放照片：仍无对焦框，且相机从 service 会话复位，`/tmp_bt/addon.log` 丢失，
无法读取 `SDK_PB_CB/PARSE/BOX_XY`。

下一步需要：
1. 把运行日志临时写到非 tmpfs（如 `/setting`，测后删除），以便复位后读取；
2. 或确认 service mode 是否支持回放（若切回放会退出 service，则需正常模式注入方案）。

## 强制/自然显示测试

持久日志（`/setting/pb_log.txt`）显示：

```
SDK_PB_CB=0x0
SDK_PB_PARSE=0x05010001   # stage=5, orient=1
SDK_PB_BOX_XY=0x1400103   # (320,259)
```

说明 EXIF 解析成功、焦点坐标有效。

- 创建 `/tmp_bt/pb_force`：**对焦框出现**，证明坐标/parse/绘制链路正确。
- 去掉 force 后自然条件不触发：
  - `VU2_CUR_PB_BASE_OFF/ENLARGE_OPEN_OFF` 当前映射读数不可信（cur_pb_base=0/enlarge=1）；
  - 已先改为 `!md3_open && g_focus_valid` 直接显示，并删除错误 state 清零。
- 最新 `demo_a7r3a_pb_final3.so` 构建完成，但部署时相机回放后会话复位，未能验证。

注意：`/setting/pb_log.txt` 是临时调试文件，下次连接后应删除。

## 对焦框自然显示成功（最终验证）

`demo_a7r3a_pb_final3.so` 注入后，用户打开带对焦位置照片：

**对焦框自然出现，功能成功。**

日志确认：

```
SDK_PB_CB=0x0
SDK_PB_PARSE=0x05010001   # stage=5
SDK_PB_BOX_XY=0x1400103   # (320,259)
```

调试期间使用的 `/setting/pb_log.txt` 已删除。

## 说明

- 当前自然显示条件为 `!md3_open && g_focus_valid`；
- A7R3A 的 VU2 播放状态偏移（cur_pb_base / enlarge_open）尚未校准，
  因此放大/缩放视图下可能仍显示对焦框；
- 后续可以修正 VU2 状态偏移，实现放大视图自动隐藏。

## VU2 状态偏移修正

通过 R3/A7R3A 数据指针表比对，确认：

- view2 vtable/real 偏移：**+0x148**
- view2 BSS 全局偏移：**+0x150**（不是 0x148）

修正后：

```
VU2_CUR_PB_BASE_OFF 0xA6CE7C
VU2_ENLARGE_OPEN_OFF 0xA6CE86
VU2_MOVIE_PB_OFF 0xA6CEA3
VU2_GROUP_PB_STAT_OFF 0xA6E338
VU2_CONT_PB_GRP_OFF 0xA6E339
```

并恢复状态门控：

```
want = !md3_open && g_focus_valid && single_pb_top && allow_stamp();
```

普通回放对焦框已成功显示；放大隐藏仍未完成。
最后一次 raw-state 日志测试中相机出现“异常”，service 会话复位，未取到 `SDK_PB_RAW_ST/RAW_ENL`。
相机已恢复 Mass Storage；VM 保持运行。

## 放大自动隐藏成功

raw-state 日志确认（修正 +0x150 后）：

```
普通视图: SDK_PB_PARSE=0x05010100  (cur_pb=1, enlarge=0)
放大视图: SDK_PB_PARSE=0x05010101  (cur_pb=1, enlarge=1)
          SDK_PB_RAW_ENL=0x1
缩小后:   SDK_PB_PARSE=0x05010100, RAW_ENL=0x0
```

用户复测：

- 普通回放：对焦框显示；
- 放大：对焦框自动隐藏；
- 缩小：对焦框恢复。

**pb_focus 功能完整成功。**

已移除 raw 调试日志并改回 `/tmp_bt/addon.log`，构建 `demo_a7r3a_pb_clean.so`。
因旧模块 FeaCore vptr 仍被 hook，clean 版重装出现 `VPTR_MISMATCH`，需要相机重启后干净注入。
相机已恢复 Mass Storage；VM 保留运行。
