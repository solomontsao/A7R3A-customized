# 验收证据

`tests/evidence/*.log.gz` 是 2026-12-18 A7R3A 最终验证的原始 addon 日志（gzip）：

- `addon-dcal-full-test.log.gz` — 屏幕校色全零/苹果 P3、遮罩、SFX 等早期完整验收。
- `addon-full-lut-staple-bulb.log.gz` — LUT 6 包 60 looks、Kodak 生效、BULB14、STAPLE。
- `addon-dualhud-final.log.gz` — 双显 PAYLOAD_OK/HOOKS、HUD=1、PARSE/GATE1/ROUTE、MODE。
- `addon-lut-pack-fix.log.gz` — v2.1：干净注入后直接点 SD 卡 LUT 包自动扫描 6 包/60 looks。
- `addon-sfx-efcs-v22-verify.log.gz` — v2.2：SFX 模式 1/2/3、TRIG_STATE、MECH_SKIP、ESHUT/EFCS 值。

解压查看：

```bash
gzip -dc tests/evidence/addon-dualhud-final.log.gz | grep -E 'SDK_DUAL_|SDK_FAULT'
```

日志含大量 `SDK_MASK_*` 周期采样；建议 grep 关键行。验收摘要见 `docs/VERIFICATION.md`。
