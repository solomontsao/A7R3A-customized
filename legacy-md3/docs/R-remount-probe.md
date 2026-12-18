# R — A7R3A guest-side READ-ONLY `/tmp_bt` remount probe (`r3a_remount_probe.py`)

Date: 2026-11-26 (UTC)
Target: **Sony ILCE-7RM3A**, firmware **1.00**, build **`37161_01.2021032401`**
USB: service mode **`054c:0336`** (Senser); mass storage **`054c:0d99`** only for the optional auto-switch
Author: `remount-prober` (subagent). **Local file work only — no camera, USB, VM or deployment was touched while writing/validating this deliverable; the lead runs it later.**

## 1. What this answers

`a7r3/work/r3a-inject/D-inject-audit.md` B5: the RAM-injection path (`deploy_ram.py`
L426–442) needs more than the 1 MiB `/tmp_bt` tmpfs provides, and its
`mount -o remount,size=16M /tmp_bt` return value is never checked. This probe
answers the decisive read-only question:

1. Is `/tmp_bt` really `tmpfs,rw,size=1024k` in **this** service-mode session?
2. Does the service terminal (BusyBox ash) accept a remount to 16 MiB, and does it
   actually apply (verified via `df -k` total + `/proc/mounts` fstype)?
3. Can the original mount (`size=1024k` + original flags) be restored **immediately**
   in the same session?

A verified 16 MiB remount means the P6 capacity patch can be skipped; a rejection
(exit 1) means the deploy path must keep its fail-closed capacity check. It is
**not** an injection GO — the probe performs no ptrace/dlopen and writes no payload.

## 2. Deliverables

| item | value |
|---|---|
| script | [`a7r3/payloads/utm/r3a_remount_probe.py`](../../payloads/utm/r3a_remount_probe.py) |
| bytes / lines | 50,273 B / 1,286 lines |
| SHA-256 | `b6870d60671184b2f0719ab72515f1e61a9d7bca76e54a5cb499d7d2897b5296` |
| description record | [`R-remount-probe.json`](R-remount-probe.json) (this doc's machine-readable form) |
| runtime report schema | `a7r3a-remount-probe/1` (exactly one JSON document on **stdout**, progress on stderr) |
| read-only guarantees | encoded in the script: fixed command list, no `writeFile`/`writeMemory`/`readBackup`, no ptrace/dlopen, no reboot; the only mutation is the `/tmp_bt` tmpfs mount-size option, reverted in-session |

## 3. How to run in the Parallels Ubuntu 24.04 VM

Prerequisites (VM, not host):

- `python3`, `pyusb`, `libusb-1.0`, `pycryptodome` (`pip install pyusb pycryptodome`);
- Sony PMCA sources importable: `PYTHONPATH=/path/to/Sony-PMCA-RE` **or** `R3A_PMCA_DIR=/path/to/Sony-PMCA-RE`;
- camera USB passed through to the VM; camera in service mode `054c:0336`
  (if it still enumerates as `054c:0d99` the script performs the PMCA
  MSC→service switch itself, exactly like `r3a_switch.py`);
- **one USB client only**: close `pmca-console`, unmount any mass-storage volume,
  do not run another probe against the camera.

```bash
# inside the VM; copy the script in first (e.g. /tmp/r3a-lab/)
cd /tmp/r3a-lab
PYTHONPATH=/path/to/Sony-PMCA-RE \
  python3 r3a_remount_probe.py >remount.json 2>remount.log
echo "exit=$?"          # 0 pass / 1 remount rejected / 2 refused,fatal,unsafe
python3 -m json.tool remount.json | head -40
```

No-camera checks (safe anywhere): `python3 r3a_remount_probe.py --self-test`
(41 pure parser/decision checks, **no USB access**) and `--help`. The script
itself writes **no host files**; only the shell redirection above creates `remount.json`.

## 4. Exact command sequence

Terminal protocol: SonySenserDevice `writeTerminal()` in 48-byte chunks (2 ms gaps),
`readTerminal()` 64-byte frames on bulk `ep=1`. Every command is framed as
`echo "<split __A7B_tag>"; <cmd>; echo "<__A7RC_tag>=$?"; echo "<split __A7E_tag>"`
(tags split across two shell-quoted strings so the TTY input echo cannot match;
`$?` is captured so `grep` rc=1 is distinguishable from a protocol timeout).
Every command is recorded as `{command, returncode, output, timeout, error, elapsed_s, ok}`.

| # | phase | command (exact) | purpose |
|---|---|---|---|
| S0 | switch (only if `054c:0d99` present) | PMCA `MscContext` open 0d99, `reset()`, `classInterfaceRequestOut(0xFF,0,0)`, `clearHalt`, SCSI INQUIRY/GetModelInfo (`ILCE-7RM3*`), `SonySenserAuthDevice.start()+authenticate()` | switch to service mode; then poll libusb for `054c:0336` (≤25 s) |
| S1 | session | `usb.util.claim_interface(dev, 0)` (20 attempts) | own interface 0 |
| S2 | session | `SonySenserAuthDevice(...).start(); authenticate()` on `054c:0336` | 3-round Senser auth |
| S3 | terminal | `SonySenserCamera.setTerminalEnable(True)` (3 attempts) | enable service terminal |
| S4 | terminal | `echo A7R3-REMOUNT-PROBE-OK` (drain first, 2 attempts) | prove the shell answers before touching mounts |
| S5 | BEFORE | `mount \| grep /tmp_bt` | raw before state |
| S6 | BEFORE | `df -k /tmp_bt` | total KiB / available (raw + parsed) |
| S7 | BEFORE | `cat /proc/mounts \| grep /tmp_bt` | authoritative fstype/options/size token |
| S8 | attempt 1 | `mount -o remount,size=16M /tmp_bt` | remount; then verify S5+S6+S7 |
| S9 | attempt 2 (only if needed) | `mount -t tmpfs -o remount,size=16M tmpfs /tmp_bt` | BusyBox fallback spelling; same verification |
| S10 | AFTER | last verification state | `after.mount`, `after.df`, `after.proc_mounts_grep` |
| S11 | diagnostic (only if both fail) | `id 2>/dev/null \|\| echo id-unavailable` | read-only hint for a rejected remount |
| S12 | rollback primary | `mount -o remount,<captured original options incl. size=1024k> /tmp_bt` | inverse remount, e.g. `mount -o remount,rw,sync,dirsync,noatime,size=1024k /tmp_bt`; verify S5+S6+S7 |
| S13 | rollback fallback | `mount -o remount,size=1024k /tmp_bt` | only if primary does not verify; verify again |
| S14 | urgent | URGENT marker + `recovery_commands[]` to stderr | only if rollback still unverified |
| S15 | cleanup (`finally`) | `SonySenserCamera.setTerminalEnable(False)` (3 attempts) | always, even on fatal error |

BEFORE and AFTER each store the **raw output plus parsed** `mount` (device,
mountpoint, fstype, options, `size_token`, `size_kb`), `df` (1K-blocks, used,
available, use%, mounted_on) and the parsed `/proc/mounts` line. `mount` output is
accepted in both `/proc/mounts` style and mount(8) `dev on dir type fs (opts)`
style; `/proc/mounts` wins as authoritative.

## 5. Success criteria and tolerance

**Remount success** — all of:

1. `fstype == "tmpfs"` from `cat /proc/mounts | grep /tmp_bt` (fallback: `mount | grep /tmp_bt`);
2. `df -k /tmp_bt` **column 2 (1K-blocks total)** within **16384 ± 1638 KiB** (10 %).

`Available` (column 4) is deliberately not used for the size decision because
`im.elf` may already use part of the tmpfs. Tolerance rationale: BusyBox `df`
rounding is covered, while a failed remount leaves ~1024 KiB — 15,360 KiB away
from 16 MiB — so it can never be mistaken for success. Note the command return
code is recorded but is not the criterion: the two required spellings are tried
in order, and only the verification result decides.

**Rollback success** — `fstype == tmpfs` and `df` total within the **captured
original total ± max(64 KiB, 10 %)** (known-good unit: 1024 ± 102 KiB).
The inverse command uses the exact option list captured before the change
(`rw,sync,dirsync,noatime,size=1024k` on the known-good unit); the fallback is
`mount -o remount,size=1024k /tmp_bt`.

## 6. Rollback decision tree

```text
[before state captured]
│
├─ BEFORE is not a confirmed /tmp_bt tmpfs, or df total missing
│    → REFUSE (fail-closed): remount.attempted=false, rollback.required=false,
│      rollback_ok=true, verdict=refused-no-remount, exit=2. Mount never touched.
│
└─ BEFORE confirmed: tmpfs, total ≈ 1024 KiB
   │
   ├─ attempt 1 verifies (total ≈ 16384 ± 1638 AND tmpfs)
   │    → success=true, attempt 2 skipped → rollback
   ├─ attempt 1 not verified → attempt 2 (`mount -t tmpfs ...`)
   │    ├─ verifies → success=true → rollback
   │    └─ does not verify → success=false, `id` diagnostic → rollback (idempotent confirmation)
   │
   └─ ROLLBACK (always attempted once any remount command was issued, including on exceptions)
      ├─ primary `mount -o remount,<original opts>` verifies
      │    → rollback_ok=true, fallback skipped
      ├─ primary not verified → fallback `mount -o remount,size=1024k`
      │    ├─ verifies → rollback_ok=true
      │    └─ does not verify → URGENT
      └─ URGENT: rollback_ok=false, urgent=true,
         stderr marker "!!! URGENT: /tmp_bt ROLLBACK FAILED — ORIGINAL MOUNT STATE
         NOT CONFIRMED !!!", rollback.recovery_commands[] printed (run them in the
         service terminal, re-check `df -k /tmp_bt; cat /proc/mounts | grep /tmp_bt`).
         If still unconfirmed: power-cycle the camera — init remounts /tmp_bt with
         size=1024k; the probe wrote nothing to flash. exit=2.
```

Final verdict / exit: `pass` (0) = 16 MiB verified **and** original restored;
`remount-rejected` (1) = both remounts failed to verify but original confirmed;
`refused-no-remount`, `unsafe-rollback-failed`, `fatal`, `partial` = exit 2.
`report.ok` only means the probe itself ran (no fatal error); always check
`rollback_ok` **first**, then `success`.

## 7. Expected JSON fields (runtime report, schema `a7r3a-remount-probe/1`)

| JSON path | meaning |
|---|---|
| `schema`, `started_utc`, `finished_utc`, `duration_s`, `host` | identity/timing (`host` = Parallels Ubuntu VM guest) |
| `target` `{camera, service_usb_id, mass_storage_usb_id, mountpoint}` | fixed target |
| `expected` `{before_fstype, before_size_kb, before_size_token, remount_target_kb, source}` | known-good BEFORE reference |
| `mode` | `service-mode` or `switch-msc-to-service` |
| `switch` | `null` or `{performed, msc_usb_id, service_usb_id, model, steps[], error}` |
| `device` `{vid,pid,bus,address,interface,claimed,claim_attempts,claim_error}` | opened `054c:0336`, interface 0 |
| `auth` `{senser_started, authenticated, error}` | Senser auth on the service device |
| `terminal` `{attempted,enabled,enable{enabled,attempts,errors},ping{ok,attempts,last_result},disable{ok,attempts,errors}}` | enable / shell ping / **finally** disable |
| `before` | BEFORE state: `commands{mount_grep,df_k,proc_mounts_grep}`, `mount{...}`, `df{...}`, `mounted`, `fstype`, `is_tmpfs`, `size_kb` (df total preferred), `size_kb_df`, `size_kb_options` |
| `before_matches_expected` `{fstype_tmpfs, size_1024_kb, observed_size_kb, observed_size_token, source}` | informational compare against the lead's known-good unit |
| `original_mount` `{mountpoint,device,fstype,options[],flags[],size_token,size_kb,size_kb_observed_df,source_format}` | captured rollback target |
| `remount` `{attempted,target_kb,tolerance_kb,commands[],attempts[{index,command,command_result,state,verification,applied}],success,applied,succeeded_on_attempt,diagnostics,note}` | both spellings, per-attempt raw outputs + verdict |
| `after` | AFTER state, same shape as `before` (last verification state) |
| `rollback` `{required,original_mount,target_kb,tolerance_kb,commands[],attempts[],ok,succeeded_on_attempt,state,recovery_commands[],recovery_note,error}` | inverse remount attempts + state after rollback |
| **`rollback_ok`** | `true` restored / `false` NOT restored / `null` not attempted |
| **`success`** | 16 MiB remount verified |
| `terminal_disabled` | `true`/`false`/`null` (null = terminal never enabled, nothing to disable) |
| `refused` | `null` or `{reason, note}` when the probe failed closed |
| `fatal_error`, `errors[]` | fatal error text / `{stage,error}` list (JSON is still printed) |
| `urgent`, `urgent_message` | urgent rollback failure marker (also printed to stderr) |
| `verdict`, `exit_code` | see §6 mapping |
| `risk_notes[]`, `safety{}` | static read-only/rollback/assumption notes and guarantees |

## 8. Safety boundary

- **No camera file creation/modification/deletion**; no `/usr`, ext2 or flash write;
  no `writeFile`/`writeMemory`/`readBackup`; no ptrace/dlopen; no Senser stop/reboot.
- The **only** mutation is the `/tmp_bt` tmpfs mount-size option. It is RAM-only and
  the inverse remount runs immediately (also from a `finally` path if anything raises
  between remount and rollback). If unverified, the camera can be power-cycled: init
  remounts `/tmp_bt` at `size=1024k` and nothing was written to flash.
- `setTerminalEnable(False)` runs in a `finally` on every path (up to 3 attempts).
  The camera is intentionally left in service mode `054c:0336` for follow-up probes.
- Fail-closed gate: the probe refuses to touch the mount unless BEFORE state is
  confirmed `tmpfs` with a parsed `df` total.
- One USB owner: no other client may use the camera interface while the probe runs.

## 9. Validation evidence (no camera used)

| check | command | result |
|---|---|---|
| static compile | `python3 -m py_compile a7r3/payloads/utm/r3a_remount_probe.py` | **PASS** |
| pure self-test | `python3 a7r3/payloads/utm/r3a_remount_probe.py --self-test` | **PASS — 41/41 checks, no USB access** (parsers, tolerance edges, refusal gate, original option capture, inverse commands, known-good compare, exit mapping) |
| stubbed end-to-end | `/tmp/r3a_remount_stub_test.py` (ephemeral harness; real probe module, fake PMCA/pyusb + fake tagged terminal + `/tmp_bt` state machine) | **PASS — 5/5 cases**: `pass`, `rejected`, `rollback-fail` (URGENT marker), `refused` (no remount issued), `switch` (MSC→service) |
| fatal path | `_load_usb_stack` forced to raise `ProbeError` | **PASS** — exactly one JSON document on stdout (`json.loads` OK), `verdict=fatal`, exit 2, no crash |
| static scan | script text | no `writeFile`/`deleteFile`/`writeMemory`/`readBackup` calls; no `ptrace`/`dlopen` call sites (only docstring/risk/safety strings); no `subprocess`/`Popen`/`os.system`/`open(`; top-level imports are stdlib only (USB/PMCA imports deferred so `--self-test` needs no USB stack) |
| JSON serialization | stub `pass` report | serializes to ~18.5 KB (exact size varies with timings), every field JSON-safe |

No USB device was enumerated or opened, and no VM was started, in any of these checks.

## 10. Caveats

1. Runs **inside the Parallels Ubuntu 24.04 VM** only (camera USB passed through); not a macOS-host tool.
2. `mount` with no arguments may print either `/proc/mounts`-style or mount(8)-style lines — both parse; `/proc/mounts` is authoritative.
3. BusyBox `mount` is assumed to accept both spellings (the repo's `deploy_ram.py` uses the first on R3). If both are rejected that is a valid negative answer (exit 1), and the original mount is re-confirmed.
4. A rejected remount is not a probe failure; inspect `remount.attempts[].command_result` + `remount.diagnostics.id` for uid/applet reasons (`rc=127` = applet missing).
5. PID of `im.elf` is irrelevant here — the probe never calls `pidof`/ptrace. `/tmp_bt` state is re-read on every run, so known-good values are only a reference.
6. PMCA drift fails fast with an install/`PYTHONPATH` hint (`fatal_error`), not a stack trace.
7. Terminal takes up to 100 ms per read and long commands have 20–30 s timeouts; a stalled terminal is reported as `timeout: true` and the remaining phases still run / rollback is still attempted.
8. This `.json` is the static deliverable record; the camera-run report the lead captures will also use schema `a7r3a-remount-probe/1` and can sit next to it (`remount.json`).

## 11. Files written by this task

- [`a7r3/payloads/utm/r3a_remount_probe.py`](../../payloads/utm/r3a_remount_probe.py)
- [`a7r3/work/r3a-inject/R-remount-probe.md`](R-remount-probe.md)
- [`a7r3/work/r3a-inject/R-remount-probe.json`](R-remount-probe.json)

No repo source file was modified. Next step for the lead: run the script in the VM,
check `rollback_ok` first (recover if false), then use `success` to decide whether
P6 is still needed; keep the fail-closed `/tmp_bt` guard in the deploy path either way.
