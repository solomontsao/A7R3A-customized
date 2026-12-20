# 验收证据

`tests/evidence/*.log.gz` 是 2026-12-18～20 A7R3A 最终验证的原始 addon 日志（gzip）：

- `addon-dcal-full-test.log.gz` — 屏幕校色全零/苹果 P3、遮罩、SFX 等早期完整验收。
- `addon-full-lut-staple-bulb.log.gz` — LUT 6 包 60 looks、Kodak 生效、BULB14、STAPLE。
- `addon-dualhud-final.log.gz` — 双显 PAYLOAD_OK/HOOKS、HUD=1、PARSE/GATE1/ROUTE、MODE。
- `addon-lut-pack-fix.log.gz` — v2.1：干净注入后直接点 SD 卡 LUT 包自动扫描 6 包/60 looks。
- `addon-sfx-efcs-v22-verify.log.gz` — v2.2：SFX 模式 1/2/3、TRIG_STATE、MECH_SKIP、ESHUT/EFCS 值。
- `addon-lutdetail-effect.log.gz` — v2.3 最终修订版：FD_DETAIL/SDK_LUT_DETAIL（默认→+7→−7→关闭）、SDK_LUT_SEL=0x0、0 SDK_FAULT。
- `lutdetail-stat.txt` — v2.3 最终修订版：启动基线 / 默认 / 匹配 +7 / 匹配 −7（只改 Level）/ 关闭恢复的 `detail bits`、raw state/copy 回读、`ovr` 1→0、`sup=1`。

解压查看：

```bash
gzip -dc tests/evidence/addon-dualhud-final.log.gz | grep -E 'SDK_DUAL_|SDK_FAULT'
```

日志含大量 `SDK_MASK_*` 周期采样；建议 grep 关键行。验收摘要见 `docs/VERIFICATION.md`。
