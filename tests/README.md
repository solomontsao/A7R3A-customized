# 验收证据

`tests/evidence/` 是 2026-12-18～20 A7R3A 验证日志（gzip 或纯文本；`.log` 因仓库 .gitignore 规则统一为 `.log.gz`）：

- `addon-dcal-full-test.log.gz` — 屏幕校色全零/苹果 P3、遮罩、SFX 等早期完整验收。
- `addon-full-lut-staple-bulb.log.gz` — LUT 6 包 60 looks、Kodak 生效、BULB14、STAPLE。
- `addon-dualhud-final.log.gz` — 双显 PAYLOAD_OK/HOOKS、HUD=1、PARSE/GATE1/ROUTE、MODE。
- `addon-lut-pack-fix.log.gz` — v2.1：干净注入后直接点 SD 卡 LUT 包自动扫描 6 包/60 looks。
- `addon-sfx-efcs-v22-verify.log.gz` — v2.2：SFX 模式 1/2/3、TRIG_STATE、MECH_SKIP、ESHUT/EFCS 值。
- `v24-auto-recovery.log.gz` — v2.4（审查前构建）：健康 detect / detach 到 host 0d99 / poll 路径报错 / `--detect --recover` 自动 attach+重启 bridge+detect OK。
- `v24-auto-recovery-final.log.gz` — v2.4 最终审查修订版：重启相机后 VM 0d99 + stale bridge → 自动恢复 → detect OK。
- `v24-final-inject.log.gz` / `v24-fl4-after-recover.txt` — 最终版恢复后 `--inject --recover` RC0、fl4 模块与 SDK 就绪输出。
- `v24-independent-step*.txt` — 独立 live acceptance（审查前构建）：healthy → detach → no-recover error → recover 7.07s → healthy。
- `v24-inject-after-recover.log.gz` — v2.4 审查前构建：恢复后 `--inject --recover` RC0 与 SDK 日志。
- `v242-poll-cs-baseline3-v242a.log` — v2.4.2a 真机：CS+3 基线 03 → 选 LUT 后 00 → 关闭恢复 03；PP state 活跃期 01f9；用户确认 -7 软/+7 锐/+3 恢复。
- `v242-poll-final-v242c.log` — 最终 v2.4.2c 真机：PP state 保持新值、reasserts=13/detail_reasserts=17/reassert_fail=0、关闭恢复基线；用户确认冷启动首进 60 项。
- `v242-final-inject.log.gz` / `v242-v242a-inject.log.gz` / `v242-final-stat.txt` — v2.4.2 注入与最终 STAT。
- `v244-default-switch-poll.log` — v2.4.4 默认值/切换重置轮询（LUT24 `00000200/00f90000000000`、Mode手动/Type3/Level+7、LUT25 回新默认）。
- `v244-final-stat.txt` / `v244-inject.log.gz` — v2.4.4 注入与验收 STAT。
- `v243-fresh-stat.txt` / `v243-quick-check.log.gz` / `v243-inject.log.gz` — v2.4.3 快速验收：LUT24 + Limit7 `0x72210`、关闭恢复 `0x2210`/sel0、reassert_fail=0。
- `v242-fields-poll-landing-effects.log` — 六字段落位轮询（Mode/VH/BW/Limit/Level 与效果切换；400 活跃样本 state==copyB）。
- `v242-fields-poll-crisp-hi.log` — Crisp7/Hi4 独立补测轮询。
- `v242-fields-final-stat.txt` — 最终 v2.4.2c STAT（bits=04702210、state=a=b=01f90002000704、ovr=1、reassert_fail=0）。
- `v242-fields-reinject-crisp-hi.log.gz` — 补测前重新注入日志。
- `v241-b-acceptance-addon.log.gz` / `v241-b-acceptance-stat.txt` — v2.4.1 用户 A→B→A：新默认 0x2210、reset 日志、STAT bits/state/copyB；copyA 异常原样记录。
- `v241-final-addon.log.gz` / `v241-final-inject.log.gz` / `v241-final-stat.txt` — 最终 addon11c + 旧 ABI3 ko 注入后的初始默认。
- `v241-rescan-addon.log.gz` / `v241-rescan-stat.txt` — 用户刷新 SD LUT 后细节恢复默认；LUT 界面未关闭（原 UI 显示），随后重选 LUT2。
- LUT 风格列表修复：无独立 raw log（诊断 debug addon 的 `SDK_LUT_STY_OPEN/AFTER/NM` 已确认 count=61/7 与名字非空）；用户实测确认“直接显示 60 项、按包过滤正常”，见 VERIFICATION。
- `addon-lutdetail-effect.log.gz` — v2.3 最终修订版：FD_DETAIL/SDK_LUT_DETAIL（默认→+7→−7→关闭）、SDK_LUT_SEL=0x0、0 SDK_FAULT。
- `lutdetail-stat.txt` — v2.3 最终修订版：启动基线 / 默认 / 匹配 +7 / 匹配 −7（只改 Level）/ 关闭恢复的 `detail bits`、raw state/copy 回读、`ovr` 1→0、`sup=1`。

解压查看：

```bash
gzip -dc tests/evidence/addon-dualhud-final.log.gz | grep -E 'SDK_DUAL_|SDK_FAULT'
```

日志含大量 `SDK_MASK_*` 周期采样；建议 grep 关键行。验收摘要见 `docs/VERIFICATION.md`。
