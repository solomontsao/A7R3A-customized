# A7R3A EV 拨盘屏蔽移植

## 结果：成功

`demo_a7r3a_ev.so` 注入：

```
SDK_A7R3A_EV_ALIVE
SDK_EV_HOOKS=0x1
SDK_OSAL_HOOK=0x6fe69d8
SDK_OSAL_ORIG=0x4053ed9
SDK_EV_INSTALL=0x0
SDK_EV_SHIELD=0x1
SDK_EV_NZ_CODE=0x0
SDK_EV_NZ_W1=0x0
SDK_EV_NZ_W2=0x0
```

用户实测：转动顶部 EV 补偿拨盘，曝光补偿值保持不变。

## A7R3A 偏移

输入模块的 GOT/real 常量实际已是 A7R3A 兼容值：

- `osal_rcv_msg_tmo` GOT 0x121C9D8
- `GetPhyKeyStatus` GOT 0x121CAA8 / real 0x84B7F9
- `GetEventStatus` GOT 0x121AD44 / real 0x84C85D

## 当前状态

- 相机 service mode，EV 模块在线；
- VM 保持运行；
- 未写 Flash。
