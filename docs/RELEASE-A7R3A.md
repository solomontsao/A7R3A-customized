# A7R3A（ILCE-7RM3A fw 1.00）纯 RAM 拓展菜单 — 最终版本

## 最终构建

`repos/a7r3-ram-extension-menu/build/demo_a7r3a_final_sfx.so`

- 大小：456,684 B
- 平台：A7R3A / 37161_01.2021032401 / viewUnified2 runtime base 0x15008000
- 注入方式：ptrace + remote mmap2 + mem_writer + dlopen（纯 RAM，仅 /tmp_bt tmpfs）

## 已验证功能（六项全部正常）

1. MD3 小卡片拓展菜单，设置5 → 设置7 →「拓展菜单」；
2. MD3 音效子菜单：开关、选择、试听、刷新 SD 正常；
3. 静音/电子快门拍照播放自定义快门音效；
4. 电子水平仪 + 直方图同显；
5. 回放照片显示对焦框；
6. EV 补偿拨盘屏蔽、关闭 MD3 后原生菜单触摸 + 全局触控。

## 关键实现

### entry_cert / MD3
- ProcMgr guard/inst 0xA48C5C/0xA48C60
- Cert getter 0x3EC8D9
- Cert guard/inst 0xA6F4D0/0xA6F4D4
- Cert vptr 0x88D998
- TextSprite setString GOT 0x121ABB4 / real 0x5DBE89 / CStr 0x5DC021

### dual_hud
- WID_HISTOGRAM 0xD9D2F364
- WID_NEW_MASTER 0xD1153927
- RecordPtr getResID GOT/real 0x121A6D8/0x798DB1
- ~RecordPtr GOT/real 0x121A634/0x798DA3
- UserGetLayoutMode GOT/real 0x8CD24C/0x29C531
- route slot/real 0x86041C/0x17A121

### pb_focus
- 编译宏 A7R3A_PB_NO_DISPTYPE（避免与 dual 冲突）
- FeaCore ptr/vptr 0x8656B4/0x9F93D0
- FeaCore SendCB 0x4FD1DD
- libObj PlaySingle GOT/real 0x121B930/0x8723F1
- ViewSinglePb slots 0x861AD8/0x861ADC/0x861B88/0x861B8C/0x861B9C
- ViewSinglePb reals 0x1EADA9/0x1EADF1/0x1F5AEB/0x1F5B75/0x1F7A2D

### shutter_sfx（本次突破）
- 真实 Uc 构造函数：0x1AE948..0x1AF0F4（.ARM.exidx 解出）
- Uc vtable GOT 槽：g_obj_base + 0x122147C
- 运行时：RAW=0x6F9E0B0，VT=0x6F9E0B8
- 用 VT 扫描真实 Uc，调用 `Uc::SetAdfCh(uc, g_adf_ch)` 注册后出声
- 默认自动注册；`/tmp_bt/sfx_uc_reg_off` 可关闭

### input / EV / touch
- osal_rcv GOT 0x121C9D8
- GetPhyKeyStatus GOT/real 0x121CAA8/0x84B7F9
- GetEventStatus GOT/real 0x121AD44/0x84C85D
- menu_touch 增加 `recover_vsm_from_mlt()`，修复轮盘/方向键后触摸短暂失效

## 使用限制

- 纯 RAM 注入仅在 service mode 有效，切正常模式重启后失效；
- MD3 为自绘 UI，不修改 Flash；
- pb_focus 关闭 GetDispType hook，以兼容 dual_hud；
- 不写 Backup/Flash。

## 当前状态

相机：service mode，final_sfx 模块在线；VM 保持运行；未写 Flash。
