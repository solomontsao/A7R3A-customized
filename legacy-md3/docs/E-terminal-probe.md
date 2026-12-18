# E — A7R3A service-terminal READ-ONLY probe (`a7r3a_terminal_probe.py`)

Date: 2026-11-26 (UTC 13:1x / +08 21:1x)
Target: **ILCE-7RM3A**, firmware **1.00**, build **`37161_01.2021032401`**
USB: Sony service mode **`054c:0336`** (Senser); MSC mode **`054c:0d99`** only for `--switch`
Author: `terminal-prober` (subagent). **Local file work only — no camera or USB command was executed while writing/validating this deliverable; the lead runs it later.**

## 1. Deliverable

| item | value |
|---|---|
| script | `a7r3/tools/a7r3a_terminal_probe.py` |
| bytes / lines | 63,646 B / 1,753 lines |
| SHA-256 | `3c0ad74df3d3427afa4137adb6fcaf93acf72109031a91448f9e4871763b4928` |
| interpreter | `a7r3/tools/zigvenv/bin/python` (CPython 3.15.0, pyusb 1.3.1, libusb_package 1.0.30.1) |
| runtime report schema | `a7r3a-terminal-probe/1` (single JSON on **stdout**; progress on stderr) |

Read-only guarantees encoded in the script: fixed hard-coded command list only (no user/extra shell commands); no `writeFile`/`writeMemory`/flash calls; no `readBackup`; no ptrace; no dlopen; no camera file writes. Host writes are limited to saved `/proc/<pid>/maps` copies and an optional `--report` JSON. `safety` block in the report states this explicitly.

## 2. How to run

```bash
PY=/Users/solomoncao/Documents/deepseek-harness/default-workspace/a7r3/tools/zigvenv/bin/python
cd /Users/solomoncao/Documents/deepseek-harness/default-workspace

# A) camera already in service mode 054c:0336 (normal case)
"$PY" a7r3/tools/a7r3a_terminal_probe.py \
      --report a7r3/work/r3a-inject/E-terminal-probe.run.json

# B) camera in mass storage 054c:0d99 -> switch with PMCA (read-only vendor/class requests + auth), then probe
"$PY" a7r3/tools/a7r3a_terminal_probe.py --switch

# C) delegate the MSC->service switch to an existing helper, then probe
"$PY" a7r3/tools/a7r3a_terminal_probe.py --switch-helper a7r3/payloads/utm/r3a_switch.py

# D) no-camera validation (never opens a USB device)
"$PY" a7r3/tools/a7r3a_terminal_probe.py --check-api
"$PY" a7r3/tools/a7r3a_terminal_probe.py --self-test

# E) optional: after disabling the terminal also send the Senser stop vendor request
#    (leaves service mode; default is to stay in service mode for follow-up probes)
"$PY" a7r3/tools/a7r3a_terminal_probe.py --restore
```

Saved maps default to `a7r3/work/r3a-inject/terminal/maps-<pid>.txt` (override `--out-dir`, disable `--no-save`). Useful flags: `--timeout 20`, `--maps-timeout 90`, `--max-procs 4`, `--pid-override 155`, `--device-timeout 10`, `--switch-timeout 30`, `--pmca-dir`, `--quiet`.

## 3. PMCA API mapping (verified in the available source)

`pmca/usb/sony.py` SHA-256 = `53ffb4d9d49cb5146623fda2b66ecb137681a6fc9ab0c98d23a51e75128af97e` (identical in `repos/Sony-PMCA-RE` and `repos/ILCE-9_Slog_Project/src/vendor`).

| PMCA symbol | source | how the probe uses it |
|---|---|---|
| `SonySenserAuthDevice.start()` | `sony.py:900` | vendor request `(1, 0x37ff, 0xd7aa)` before auth |
| `SonySenserAuthDevice.authenticate()` | `sony.py:918` | 3-round SHA1/SHA256 challenge (0336 uses full key material) |
| `SonySenserCamera.setTerminalEnable(enable)` | `sony.py:1031` | product-info `(0, 0x00f1)` + `dump8(1/0)`; then adjust-control `(0x601,0x1f)` + `dump8(2/0)` (adjust failure swallowed by PMCA) |
| `SonySenserDevice.sendSenserPacket(pFunc,data)` | `sony.py:847` | SenserPacketHeader framing (size,pFunc,sequence,version,miconType,offsetType,response); `minSize=0` only for PID `0x0336` |
| `SonySenserDevice.readTerminal()` | `sony.py:878` | `driver.read(0x40, ep=1, timeout=100)`; returns `b''` on `GenericUsbException` |
| `SonySenserDevice.writeTerminal(data)` | `sony.py:884` | `driver.write(data[:0x40], ep=1)` loop |
| `SonySenserAuthDevice.stop()` | `sony.py:906` | only with `--restore`: vendor request `(1, 0xc800, 0x2855)` |
| `GenericUsbDriver.read(length, ep=0, timeout=None)` / `write(data, ep=0)` | `driver/generic/__init__.py:93,96` | bulk endpoints; ep index 1 = terminal |
| `libusb.UsbBackend` | `driver/generic/libusb.py:51` | wraps pyusb; `default_timeout=5000`; subclassed with `reset()` no-op (macOS) |
| `MscContext.openDevice` / `MscDevice.getDeviceInfo` / `SonyExtCmdCamera.getCameraInfo` | `libusb.py:24`, `usb/__init__.py:57`, `sony.py` | only for `--switch` (SCSI INQUIRY + model check) |

## 4. Terminal protocol implemented

Adapted from `repos/a7r3-ram-extension-menu/tools/ram_loader/terminal_shell.py` (MIT, clean-room helper):

1. tag frame: `echo "<A7B_hex6>""<hex6>"; <cmd>; echo "__RC=$?__"; echo "<A7E_hex6>""<hex6>"\n`
   — the tag is split across two shell-quoted strings so the TTY **echo of the input line** can never match the real start/end tag output.
2. Host writes in **48-byte chunks** with 2 ms gaps; camera frames are **64 bytes** (`0x40`) on bulk endpoint index 1.
3. Output is CRLF/CR-normalised incrementally; the start-tag line and end-tag line are matched with compiled regexes (search cursor advanced, no rescan of the whole maps output).
4. `__RC=<exit code>__` is appended by the host and stripped, so `mount | grep /tmp_bt` not-mounted (`rc=1`) is distinguishable from a protocol failure (`TimeoutError`).

Fixed command list: `pidof im.elf`, `cat /proc/<pid>/comm`, `cat /proc/<pid>/maps`, `mount | grep /tmp_bt`, `df -k /tmp_bt`. If `pidof` yields nothing, one read-only fallback runs: `grep -l im.elf /proc/[0-9]*/comm`.

## 5. Expected report fields

| JSON path | meaning |
|---|---|
| `schema`, `version`, `mode` (`usb`/`self-test`), `target`, `read_only`, `safety` | identity / read-only guarantees |
| `started_utc`, `finished_utc`, `duration_s`, `args` | timing and effective CLI |
| `pmca` `{dir, module_file, sony_py, sony_py_sha256}` | exact PMCA source used |
| `libusb` `{path, backend, note}` | macOS dylib actually loaded |
| `api_checks` | every PMCA symbol/signature used, verified before USB work |
| `switch` | `null` unless `--switch`/`--switch-helper`: steps, SCSI INQUIRY, model, wait time |
| `device` `{vid,pid,bus,address,interface,claimed,default_timeout_ms}` | opened `054c:0336`, interface 0 claimed |
| `auth` `{started,authenticated}` | Senser auth result |
| `terminal` `{enabled, disable:{ok,attempts,errors}, senser_stopped?}` | enable + **finally** disable outcome |
| `commands[]` | one entry per issued command: `name, command, ok, returncode, stdout / error, elapsed_s` |
| `pidof` `{command, method, stdout, returncode, pids}` | `pidof im.elf` result (method `pidof` / `grep_proc_comm` / `pid_override`) |
| `procs[]` | per PID: `comm`, `comm_matches_im_elf`, `maps{ok,returncode,bytes,lines,libs{lib:{present,count,example}},all_required_present,saved,sha256}` |
| `primary_pid` | PID whose maps drive the top-level `libs` check (prefers comm `im.elf`) |
| `libs` `{required, present, examples, counts, all_present}` | the six required libraries |
| `tmp_bt` `{mount, mounted, df{stdout,returncode,parsed}, available}` | `mount \| grep /tmp_bt` + `df -k /tmp_bt` |
| `saved_files[]` `{path,bytes,lines,sha256}` | host-side maps copies |
| `errors[]` `{stage,error}` | non-fatal per-stage failures (fatal ones set `ok=false`) |
| `known_good` | informational compare against the lead-provided known-good unit |
| `ok` | probe completed without fatal error (`true` even if checks are partial) |
| `verdict` | `pass` / `partial` / `fail` |

`verdict = pass` requires: clean terminal disable, primary PID found, all six required libs present in its maps, and `/tmp_bt` mounted. Exit codes: `0` pass, `1` partial, `2` fail/fatal/config.

**Known-good reference (lead-provided, this A7R3A unit; see also `a7r3/work/r3a-inject/LEAD-terminal-result.md`):** `im.elf` PID **155**, maps **42,536 bytes**, `/tmp_bt` **tmpfs, 1 MB (1024 × 1K blocks)**, all six required libs present. A run on that unit should print `"verdict": "pass"` and `known_good.checks.*.match` all `true` (PID/size are informational only — they may legitimately drift between boots).

## 6. Validation evidence (no camera used)

| check | command | result |
|---|---|---|
| static compile | `python -m py_compile a7r3/tools/a7r3a_terminal_probe.py` | **PASS** |
| PMCA API present | `python a7r3/tools/a7r3a_terminal_probe.py --check-api` | **PASS** — all 11 symbol groups + 4 pyusb calls present; `libusb` backend = zigvenv `libusb_package/libusb-1.0.dylib`; pmca dir = `repos/Sony-PMCA-RE` |
| fake PMCA end-to-end | `python a7r3/tools/a7r3a_terminal_probe.py --self-test` | **PASS (3/3 cases)** — `service-mode-pass` 11/11 checks, `switch-msc-pass` 14/14, `maps-timeout-restores` 9/9 (forced maps timeout: `verdict=partial`, terminal still disabled in `finally`) |
| **real PMCA classes + stub USB backend** | local stub test (`GenericUsbDriver` real, backend fake) | **PASS (10/10)** — real `SonySenserDevice` terminal round-trip: `shell_command(dev,"echo HI") == "HI"`, `run_shell(dev,"pidof im.elf")` rc 0 / stdout `123`; real `SonySenserCamera.setTerminalEnable(True/False)` emits product-info `pFunc 0x10` then adjust-control `pFunc 0x40` with payload value 1/0 |
| forbidden operations | static scan for `writeFile/writeMemory/readBackup/ptrace/dlopen` | no calls (only docstring/safety strings and the API-presence check for `readFile`) |

The real-PMCA stub test is the important one: it proves the probe's terminal framing works against the **actual PMCA** `readTerminal/writeTerminal/sendSenserPacket` code, not just against the probe's own mock. No USB device was enumerated or opened in any validation.

## 7. Caveats (PMCA / macOS)

1. **macOS libusb**: pyusb finds **no default backend** on this host (`usb.backend.libusb1.get_backend() == None`). The probe therefore auto-loads the zigvenv's bundled `libusb_package/libusb-1.0.dylib` (override with `A7R3_LIBUSB=/path/to/libusb-1.0.dylib`). Without this, every `usb.core.find(..., backend=None)` returns nothing.
2. **No USB reset on the service device**: the probe wraps `UsbBackend` in a subclass whose `reset()` is a no-op. PMCA's `UsbBackend.reset()`/`detach_kernel_driver` behaviour is unreliable on macOS and a reset can drop the `0336` device mid-probe. Interface 0 is claimed with up to 50 retries (0.2 s apart).
3. **`--switch` on macOS is the risky path**: the MSC `054c:0d99` device may be claimed by the mounted volume or by Sony's Camera Driver kext (PMCA README: macOS mass-storage needs Sony's Camera Driver). Unmount first (`diskutil unmountDisk …`), close Photos/Dropbox/Google Drive/pmca-console, or run the switch in the UTM lab and pass `--switch-helper` / start the probe with the camera already in `0336`. Overriding `driver.reset()`/`classInterfaceRequestOut` follows the repo-proven `r3a_switch.py` sequence.
4. **`/proc/<pid>/maps` is large (~42.5 KB) over a 64-byte terminal**: expect a few seconds; default `--maps-timeout 90`. If the camera terminal stalls, the command is reported as a `TimeoutError` and the remaining checks still run.
5. **Terminal restore is unconditional**: whenever a service session was opened, `finally` calls `setTerminalEnable(False)` (up to 3 attempts) even if enabling or command collection raised. **`--restore` is opt-in** because, like `deploy_ram.py`, follow-up work may need service mode to stay alive; default leaves the camera in service mode with the terminal disabled.
6. **PID/size drift**: `known_good` compares against PID 155 / 42,536-byte maps, but `verdict` never depends on those values.
7. **PMCA version drift**: `--check-api` fails fast (exit 2) listing any missing symbol if the local `pmca` checkout differs. The script targets the checkout at `repos/Sony-PMCA-RE` (also searched: `A7R3_PMCA_DIR`, `repos/ILCE-9_Slog_Project/src/vendor`, sibling checkout).
8. **Terminal is a BusyBox ash**: `pidof`, `grep`, `cat`, `mount`, `df` and `$?` are used; a missing applet shows as rc 127 and the pidof fallback covers a missing `pidof`.

## 8. Files written by this task

- `a7r3/tools/a7r3a_terminal_probe.py`
- `a7r3/work/r3a-inject/E-terminal-probe.md`
- `a7r3/work/r3a-inject/E-terminal-probe.json`

No repo source file was modified. The only runtime artifacts the lead should expect are `a7r3/work/r3a-inject/terminal/maps-<pid>.txt` and, if `--report` is passed, the JSON report (both host-side only).
