# A7R3A entry_cert / MD3 拓展菜单移植

## 结果：成功

### entry_cert 入口

A7R3A 偏移：

| 项 | A7R3A |
|---|---|
| CmnViewProcessDataMgr guard/inst | 0xA48C5C / 0xA48C60 |
| CertificationLogo getter | 0x3EC8D9 |
| CertificationLogo guard/inst | 0xA6F4D0 / 0xA6F4D4 |
| CertificationLogo vptr | 0x88D998 |
| TextSprite::setString(uint) GOT | 0x121ABB4 |
| setString(uint) real | 0x5DBE89 |
| setString(const char*) real | 0x5DC021 |

实测：

- 设置5 → 第7页「设置7」出现「拓展菜单」；
- 点击触发 `SDK_CERT_EXEC` / `SDK_CERT_TRIGGERED`。

### MD3 UI

- 生成 `src/md3_demo_labels.h`（44 labels, 60,435 alpha bytes）；
- 构建 `build/demo_a7r3a_md3.so`（401,212 B）；
- 注入成功，点击「拓展菜单」后出现 MD3 双页卡片界面；
- 用户实测：
  - 触摸点击卡片/开关正常；
  - 分页/第 2 页正常；
  - 主题下拉切换正常；
  - MENU/退出关闭正常。

**entry_cert + MD3 自绘菜单移植成功。**

## 当前完整 demo 模块

`demo_a7r3a_md3.so` 内含：

- entry_cert
- MD3 UI
- input（触摸/按键）
- dual_hud（安装成功，ID 映射未完成）
- pb_focus（已验证）
- shutter_sfx（安装成功，声音 Uc 未完成）

相机 service mode，模块在线；VM 运行中。
