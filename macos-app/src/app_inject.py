#!/usr/bin/env python3
"""A7R3A Injector helper: drive the Linux-VM RPC bridge.

All camera USB work (Mass Storage -> service switch, Senser terminal, file
writes, shell commands, ptrace/mmap/dlopen) goes through the VM bridge
(r3a_rpc_bridge.py, TCP 9999).  The macOS app only builds ARM helper ELFs
locally and sends them over the bridge.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import traceback
from pathlib import Path

APP = Path(__file__).resolve().parent
RES = APP.parent
VENDOR = APP / "vendor"
ZIG = APP / "zig"
PAYLOAD = APP / "A7R3A-expanded-menu.so"
FL4 = APP / "a7r3_fl4_r3a.ko"
DUAL_BIN = APP / "dual_hud_payload.bin"

for p in (str(APP), str(VENDOR)):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("A7R3_ASM_BACKEND", "zig")
os.environ.setdefault("A7R3_ZIG", str(ZIG))
os.environ.setdefault("ZIG_LIB_DIR", str(APP / "ziglib"))
os.environ.setdefault("A7R3_TMPBT_REMOUNT", "never")
os.environ.setdefault("A7R3_TMPBT_KB", "16384")

DEFAULT_HOST = os.environ.get("A7R3_VM_HOST", "10.211.55.5")
DEFAULT_PORT = int(os.environ.get("A7R3_VM_PORT", "9999"))


def emit(event: str, **kw):
    print("EVENT:" + json.dumps({"type": event, **kw}, ensure_ascii=False), flush=True)


class BridgeConnectError(RuntimeError):
    """Connection/recovery failure (as opposed to an operation error)."""


def log(msg: str):
    print(msg, flush=True)


def clean_terminal(text: str, cmd: str = "") -> str:
    out = []
    for line in text.replace("\r", "\n").splitlines():
        st = line.strip()
        if not st:
            continue
        if st.startswith("/usr/share/app #"):
            continue
        if cmd and st == cmd.strip():
            continue
        if cmd and cmd.strip().startswith(st) and len(st) > 4:
            continue
        if st.startswith('echo "'):
            continue
        if st in ('"', "''", "'"):
            continue
        if len(st) <= 4 and st.startswith('"'):
            continue
        if st.startswith("__B") or st.startswith("__E"):
            continue
        if "__B" in st and "__" in st and len(st) < 40:
            continue
        out.append(line)
    return "\n".join(out)


class Rpc:
    def __init__(self, host, port, timeout=20):
        self.sock = socket.create_connection((host, port), timeout=timeout)

    def call(self, obj, timeout=60):
        data = json.dumps(obj).encode()
        self.sock.settimeout(timeout)
        self.sock.sendall(struct.pack(">I", len(data)) + data)
        hdr = self.sock.recv(4)
        if len(hdr) < 4:
            raise RuntimeError("VM bridge 已关闭连接")
        n = struct.unpack(">I", hdr)[0]
        buf = b""
        while len(buf) < n:
            part = self.sock.recv(n - len(buf))
            if not part:
                raise RuntimeError("VM bridge 读取不完整")
            buf += part
        return json.loads(buf.decode())

    def sh(self, cmd, timeout=30):
        last = None
        for _ in range(3):
            try:
                r = self.call({"op": "sh", "cmd": cmd, "timeout": timeout}, timeout=max(30, timeout + 15))
            except Exception as exc:
                last = exc
                time.sleep(0.5)
                continue
            if r.get("ok"):
                return clean_terminal(r.get("out", ""), cmd)
            last = r.get("err")
            if "Timeout" not in str(last) and "GenericUsb" not in str(last):
                break
            time.sleep(0.5)
        raise RuntimeError(f"VM bridge shell 失败: {last}")

    def write(self, path, data):
        r = self.call({"op": "write", "path": path,
                       "data_b64": base64.b64encode(data).decode(),
                       "md5": hashlib.md5(data).hexdigest()}, timeout=180)
        if not r.get("ok"):
            raise RuntimeError(f"VM bridge 写文件失败: {r.get('err')}")
        return r

    def read(self, path, max_bytes=1 << 20):
        r = self.call({"op": "read", "path": path, "max": max_bytes}, timeout=60)
        if not r.get("ok"):
            raise RuntimeError(f"VM bridge 读文件失败: {r.get('err')}")
        return base64.b64decode(r["data_b64"])

    def close(self):
        # Do not send op=close: the bridge exits on that op. Just drop the socket.
        try:
            self.sock.close()
        except Exception:
            pass


class Backend:
    def __init__(self, rpc):
        self.rpc = rpc
        self.sh = rpc.sh

    def writeFile(self, path, fileobj):
        data = fileobj.read() if hasattr(fileobj, "read") else bytes(fileobj)
        self.rpc.write(path, data)

    def readFile(self, path, fileobj):
        fileobj.write(self.rpc.read(path))


# ---------------------------------------------------------------------------
# v2.4: stale-camera-handle recovery
#
# If the camera is re-plugged / power-cycled, Parallels can put it back on the
# macOS host (054c:0d99) while the VM bridge still holds the old USB handle.
# The old bridge then answers ping with a Timeout/GenericUsb error forever.
# On an explicit 检测 VM / 注入 request (--recover), try one bounded recovery:
#   1. find the running Parallels VM whose Network.ipAddresses contains host;
#   2. attach the present Sony camera to that VM if the guest cannot see it;
#   3. restart ONLY the bridge listener in the guest (camera must be visible);
#   4. re-ping until the bridge is ready.
# Polls (3 s timer) never pass --recover, so a missing camera cannot cause a
# retry loop.  Injection still runs only after ping succeeds.
# ---------------------------------------------------------------------------

PRLCTL_CANDIDATES = ("/usr/local/bin/prlctl", "/usr/bin/prlctl", "/opt/homebrew/bin/prlctl")
PRLSRVCTL_CANDIDATES = ("/usr/local/bin/prlsrvctl", "/usr/bin/prlsrvctl", "/opt/homebrew/bin/prlsrvctl")


def _host_tool(candidates):
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return shutil.which(os.path.basename(candidates[0]))


def _host_run(cmd, timeout=20):
    try:
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, timeout=timeout)
    except Exception:
        return None


def _parallels_vm_for_host(host):
    """Return the running Parallels VM whose guest IP matches the bridge host."""
    exe = _host_tool(PRLCTL_CANDIDATES)
    if not exe:
        return None
    r = _host_run([exe, "list", "-i", "-j"], timeout=20)
    if not r or r.returncode != 0:
        return None
    try:
        vms = json.loads(r.stdout)
    except Exception:
        return None
    running = [v for v in vms if str(v.get("State", "")).lower() == "running"]
    # An explicit VM name wins (old A7R3A_VM_NAME spelling is accepted too).
    wanted = (os.environ.get("A7R3_VM_NAME") or os.environ.get("A7R3A_VM_NAME") or "").strip()
    if wanted:
        for vm in running:
            if vm.get("Name") == wanted:
                return wanted
        return None
    for vm in running:
        net = vm.get("Network") or {}
        for addr in (net.get("ipAddresses") or []):
            if addr.get("ip") == host:
                return vm.get("Name")
    # No IP match: fail closed instead of guessing a sole unrelated VM.
    return None


def _vm_has_sony(vm):
    exe = _host_tool(PRLCTL_CANDIDATES)
    if not exe:
        return False
    r = _host_run([exe, "exec", vm, "lsusb | grep -Ei '054c:(0d99|0336|02a9)'"], timeout=15)
    return bool(r and r.returncode == 0 and "054c:" in (r.stdout or "").lower())


def _sony_usb_names_on_host():
    """Names accepted by `prlctl set --device-connect`, from Parallels' USB list."""
    exe = _host_tool(PRLSRVCTL_CANDIDATES)
    if not exe:
        return []
    r = _host_run([exe, "usb", "list", "-j"], timeout=15)
    if not r or r.returncode != 0:
        return []
    try:
        rows = json.loads(r.stdout)
    except Exception:
        return []
    names = []
    for row in rows:
        sysname = str(row.get("System name", ""))
        parts = sysname.split("|")
        if len(parts) < 3:
            continue
        if parts[1].lower() != "054c" or parts[2].lower() not in ("0d99", "0336", "02a9"):
            continue
        if row.get("Present-On-Host") == "YES" and row.get("Connected-To-Vm") != "YES":
            name = str(row.get("Name", ""))
            if name:
                names.append(name)
    return names


def _sony_connected_other_vm(vm):
    """Return the other VM name if the Sony camera is currently assigned to it."""
    exe = _host_tool(PRLSRVCTL_CANDIDATES)
    if not exe:
        return None
    r = _host_run([exe, "usb", "list", "-j"], timeout=15)
    if not r or r.returncode != 0:
        return None
    try:
        rows = json.loads(r.stdout)
    except Exception:
        return None
    for row in rows:
        parts = str(row.get("System name", "")).split("|")
        if (len(parts) < 3 or parts[1].lower() != "054c" or
                parts[2].lower() not in ("0d99", "0336", "02a9")):
            continue
        if row.get("Connected-To-Vm") == "YES":
            used = str(row.get("Used-By-Vm-Name", ""))
            if used and used != vm:
                return used
    return None


def _attach_sony_to_vm(vm, wait_seconds=10.0):
    """Ensure the Sony camera is visible to the guest.

    After a bridge kill/camera reset the camera can disappear for a few
    seconds before re-enumerating (sometimes directly on the VM as 0d99).
    Poll for that transition before deciding attach is impossible.
    """
    if _vm_has_sony(vm):
        return True
    exe = _host_tool(PRLCTL_CANDIDATES)
    if not exe:
        return False
    other = _sony_connected_other_vm(vm)
    if other:
        emit("log", message=f"自动恢复中止：相机当前连接到另一个 VM（{other!r}），不会强行抢占。")
        return False
    tried = set()
    deadline = time.time() + wait_seconds
    while True:
        if _vm_has_sony(vm):
            return True
        # Only attach a device that a successful `prlsrvctl usb list -j`
        # explicitly reports as present-on-host and not connected to a VM.
        # Never fall back to hard-coded names: if enumeration fails we cannot
        # prove ownership and must fail closed.
        names = _sony_usb_names_on_host()
        for name in names:
            if not name or name in tried:
                continue
            tried.add(name)
            r = _host_run([exe, "set", vm, "--device-connect", name], timeout=25)
            if r and r.returncode == 0:
                emit("log", message=f"Parallels USB: attach {name!r} 成功")
                # Give the guest 6 s to enumerate the device (it may switch
                # from 0d99 MSC to 0336 service as the bridge opens it).
                for _ in range(12):
                    time.sleep(0.5)
                    if _vm_has_sony(vm):
                        return True
        if time.time() >= deadline:
            return _vm_has_sony(vm)
        time.sleep(0.6)


def _restart_vm_bridge(vm):
    """Restart the bridge listener after verifying the script before any kill.

    The target must already be visible to the guest.  Only kill a 9999 listener
    whose /proc cmdline is r3a_rpc_bridge.py; verify its cwd contains the
    script and /usr/bin/python3 exists BEFORE signalling it.  If anything is
    unknown, leave the old bridge untouched (fail closed).
    """
    exe = _host_tool(PRLCTL_CANDIDATES)
    if not exe or not _vm_has_sony(vm):
        return False
    cmd = (
        "owner=$(fuser 9999/tcp 2>/dev/null | tr -d ' '); "
        "if [ -n \"$owner\" ]; then "
        "  for p in $owner; do "
        "    tr '\\0' ' ' < /proc/$p/cmdline 2>/dev/null | grep -q r3a_rpc_bridge.py "
        "      || { echo PORT_OTHER; exit 4; }; "
        "  done; "
        "  brdir=$(readlink /proc/${owner%% *}/cwd); "
        "  [ -f \"$brdir/r3a_rpc_bridge.py\" ] || { echo NO_BRIDGE_SCRIPT; exit 3; }; "
        "  [ -x /usr/bin/python3 ] || { echo NO_PYTHON; exit 5; }; "
        "  kill $owner 2>/dev/null || true; sleep 1; "
        "  if kill -0 $owner 2>/dev/null; then kill -9 $owner 2>/dev/null || true; sleep 1; fi; "
        "else "
        "  brdir=/tmp/vmbridge; "
        "  [ -f \"$brdir/r3a_rpc_bridge.py\" ] || { echo NO_BRIDGE_SCRIPT; exit 3; }; "
        "  [ -x /usr/bin/python3 ] || { echo NO_PYTHON; exit 5; }; "
        "fi; "
        "cd \"$brdir\" && nohup /usr/bin/python3 -u r3a_rpc_bridge.py "
        ">/tmp/vmbridge.log 2>&1 </dev/null & echo BRIDGE_STARTED"
    )
    r = _host_run([exe, "exec", vm, cmd], timeout=25)
    out = (r.stdout or "") if r is not None else ""
    for marker, msg in (
        ("PORT_OTHER", "自动恢复中止：9999 监听进程不是 r3a_rpc_bridge.py。"),
        ("NO_BRIDGE_SCRIPT", "自动恢复中止：bridge 脚本不存在（未杀旧 bridge）。"),
        ("NO_PYTHON", "自动恢复中止：/usr/bin/python3 不存在（未杀旧 bridge）。"),
    ):
        if marker in out:
            emit("log", message=msg)
    return bool(r and r.returncode == 0 and "BRIDGE_STARTED" in out)


def _wait_for_bridge(host, port, seconds=45):
    deadline = time.time() + seconds
    last = None
    while time.time() < deadline:
        try:
            rpc = Rpc(host, port, timeout=3)
            ping = rpc.call({"op": "ping"}, timeout=8)
            if ping.get("ok"):
                return rpc, ping
            last = str(ping.get("err", ""))
            rpc.close()
            # Bridge is listening but already reports a USB/timeout error:
            # another restart cycle is more useful than waiting 45 s.
            if _looks_recoverable(last):
                emit("log", message=f"重启后的 bridge 仍返回相机错误: {last}")
                return None
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(1.0)
    emit("log", message=f"等待自动恢复后的 bridge 超时: {last}")
    return None


def _auto_recover_bridge(host, port):
    """Best-effort stale-handle recovery.  Returns (rpc, ping) or None."""
    emit("status", message="检测到相机句柄失效：尝试自动恢复（Parallels USB → 重启 VM bridge）…")
    vm = _parallels_vm_for_host(host)
    if not vm:
        emit("log", message="未找到匹配的 Parallels VM；请手动检查 USB 直通与 VM bridge。")
        return None
    emit("log", message=f"自动恢复：Parallels VM = {vm!r}")
    if not _attach_sony_to_vm(vm):
        emit("log", message="自动恢复：相机未出现在 VM 的 lsusb 中（可能未连接或不在 Parallels 中）。")
        return None
    emit("log", message="自动恢复：相机已在 VM 中，正在重启 bridge …")
    if not _restart_vm_bridge(vm):
        emit("log", message="自动恢复：无法重启 bridge（/tmp/vmbridge/r3a_rpc_bridge.py 缺失或 prlctl exec 失败）。")
        return None
    got = _wait_for_bridge(host, port, seconds=45)
    if got:
        emit("log", message="自动恢复成功：VM bridge 已重新连接。")
    return got


def _looks_recoverable(err):
    low = str(err).lower()
    return any(k in low for k in (
        "genericusb", "timeout", "connectionrefused", "connection refused",
        "no route", "connection reset", "bridge 已关闭", "读取不完整", "broken pipe",
        "errno 111", "errno 61", "no such device", "errno 19", "enodev",
    ))


def connect(host, port, allow_recover=False):
    emit("status", message=f"连接 VM bridge {host}:{port} …")
    rpc = None
    try:
        rpc = Rpc(host, port)
        ping = rpc.call({"op": "ping"}, timeout=60)
    except Exception as exc:
        ping = {"ok": False, "err": f"{type(exc).__name__}: {exc}"}
    if not ping.get("ok"):
        err = str(ping.get("err", ""))
        if allow_recover and _looks_recoverable(err):
            # Do NOT close the old bridge yet: recovery preflights VM/camera/
            # listener and only then restarts.  An abort leaves it untouched.
            for _cycle in range(2):
                got = _auto_recover_bridge(host, port)
                if got:
                    rpc, ping = got
                    break
                time.sleep(1.0)
        if not ping.get("ok"):
            if rpc is not None:
                try:
                    rpc.close()
                except Exception:
                    pass
            if _looks_recoverable(err):
                recover_note = ("\n（自动恢复未成功；可查看上方日志中的具体中止原因）"
                                if allow_recover else "")
                raise BridgeConnectError(
                    "VM bridge 在运行，但相机句柄已失效/相机不在 VM 中。" + recover_note + "\n"
                    "请检查：\n"
                    "1. 相机是否已 attach 到 Linux VM（lsusb 应显示 054c:0d99 或 054c:0336）；\n"
                    "2. 重插/重启相机后，在 VM 中重启 bridge：\n"
                    "   fuser -k 9999/tcp\n"
                    "   cd /tmp/vmbridge && /usr/bin/python3 -u r3a_rpc_bridge.py\n"
                    "3. 看到 BRIDGE_READY 后点 App 的「检测 VM」（v2.4 会自动尝试 USB 重连 + 重启 bridge）。\n"
                    f"原始错误：{err}"
                )
            raise BridgeConnectError(f"VM bridge ping 失败: {err}")
    raw = str(ping.get("pid", ""))
    import re
    found = re.findall(r"(?m)^\s*(\d{1,7})\s*$", raw)
    pid = found[-1] if found else "155"
    emit("vm", connected=True, host=host, port=port, pid=pid)
    return rpc, pid


def ensure_tmpbt(rpc):
    try:
        mount = rpc.sh("mount | grep /tmp_bt", timeout=10)
    except Exception:
        mount = ""
    if "tmpfs" not in mount or "size=16384k" not in mount:
        try:
            rpc.sh("mount -o remount,size=16M /tmp_bt", timeout=10)
        except Exception:
            pass
    emit("log", message=f"/tmp_bt: {mount}")


def ensure_fl4(rpc):
    """Upload + insmod the fl4 R3A kernel module (LUT/BULB14/STAPLE)."""
    try:
        mods = rpc.sh("cat /proc/modules", timeout=10)
    except Exception:
        mods = ""
    if "a7r3_fl4" in mods:
        emit("log", message="fl4 内核模块已加载，跳过 insmod")
        return True
    if not FL4.is_file():
        emit("log", message=f"缺少 {FL4.name}，LUT/BULB14/STAPLE 将不可用")
        return False
    emit("status", message="上传并加载 fl4 R3A 内核模块 …")
    rpc.write("/tmp_bt/a7r3_fl4_r3a.ko", FL4.read_bytes())
    out = rpc.sh("insmod /tmp_bt/a7r3_fl4_r3a.ko 2>&1; echo RC_$?", timeout=60)
    emit("log", message=out[-1200:])
    ok = "installed 5/5 hooks" in out or "RC_0" in out
    if ok:
        time.sleep(0.8)
        emit("log", message="fl4 内核模块已加载（5/5 hooks）")
    else:
        emit("log", message="fl4 insmod 未确认成功；LUT/BULB14/STAPLE 可能不可用")
    return ok


def upload_dual_hud_payload(rpc):
    """Upload the A7R3A dual-HUD (level+histogram) runtime payload."""
    if not DUAL_BIN.is_file():
        emit("log", message=f"缺少 {DUAL_BIN.name}，双显将使用内嵌 fallback（若可用）")
        return False
    rpc.write("/tmp_bt/dual_hud_payload.bin", DUAL_BIN.read_bytes())
    emit("log", message=f"已上传双显载荷 {DUAL_BIN.name} ({DUAL_BIN.stat().st_size} B)")
    return True


def detect(host, port, recover=False):
    rpc, pid = connect(host, port, allow_recover=recover)
    emit("detect", connected=True, host=host, port=port, pid=pid,
         mode="vm-bridge", payload_bytes=PAYLOAD.stat().st_size)
    rpc.close()
    return 0


def inject(host, port, recover=False):
    rpc, pid = connect(host, port, allow_recover=recover)
    try:
        emit("status", message="检查 VM 侧 /tmp_bt …")
        ensure_tmpbt(rpc)
        try:
            rpc.sh(": > /tmp_bt/addon_quit", timeout=5)
        except Exception:
            pass
        time.sleep(2.5)
        # Safety gate: verify the exact A7R3A fw1.00 build BEFORE touching the kernel module.
        try:
            fw_ver = rpc.sh("/bin/busybox cat /version.txt 2>/dev/null; echo; /bin/busybox cat /usr/version.txt 2>/dev/null", timeout=10)
        except Exception as exc:
            raise RuntimeError(f"无法读取相机 /version.txt；为避免误刷，停止注入: {exc}")
        if "37161_01.2021032401" not in fw_ver:
            raise RuntimeError(
                "固件预检未通过：本构建仅支持 ILCE-7RM3A fw 1.00 build 37161_01.2021032401；"
                f"当前 /version.txt = {fw_ver.strip()[:120]!r}。已停止，未加载 fl4 / 未注入菜单。"
            )
        emit("log", message="固件预检通过：37161_01.2021032401（ILCE-7RM3A fw 1.00）")
        ensure_fl4(rpc)
        upload_dual_hud_payload(rpc)
        try:
            rpc.sh("rm -f /tmp_bt/addon_quit /tmp_bt/addon_dry /tmp_bt/addon_live", timeout=10)
        except Exception:
            pass
        import deploy_ram
        deploy_ram.require_usb_runtime = lambda: None
        be = Backend(rpc)
        emit("status", message=f"开始注入 A7R3A 拓展菜单（im.elf PID {pid}，{PAYLOAD.stat().st_size} B）…")

        def _log_since_quit():
            try:
                txt = rpc.sh("/bin/busybox tail -c 30000 /tmp_bt/addon.log", timeout=10)
                return txt.rsplit("SDK_A7R3A_PORT_QUIT", 1)[-1]
            except Exception:
                return ""

        rc = 1
        last_exc = None
        for attempt in range(1, 4):
            try:
                rc = deploy_ram.cmd_deploy(be, rpc.sh, PAYLOAD, False, force=True,
                                           expected_pid=int(pid) if pid.isdigit() else 155)
                break
            except Exception as exc:
                last_exc = exc
                rc = 1
                emit("log", message=f"deploy 第 {attempt} 次返回异常：{exc}")
                time.sleep(1.5)
                chk = _log_since_quit()
                if "SDK_A7R3A_PORT_ALIVE" in chk and "SDK_TAB7_INSTALLED=0x1" in chk:
                    rc = 0
                    emit("log", message="已确认 addon 实际加载成功（SDK_TAB7_INSTALLED=1），按成功处理")
                    break
                if attempt < 3:
                    emit("status", message=f"注入遇到瞬态错误，2 秒后重试（{attempt+1}/3）…")
                    try:
                        ensure_tmpbt(rpc)
                        rpc.sh("rm -f /tmp_bt/sdk_mem_writer /tmp_bt/sdk_show_hex /tmp_bt/sdk_mmap /tmp_bt/sdk_cflush /tmp_bt/sdk_stub.bin /tmp_bt/sdk_dlopen /tmp_bt/addon_dry", timeout=10)
                    except Exception:
                        pass
                    time.sleep(2)
        if rc != 0:
            if last_exc is not None:
                raise last_exc
            raise RuntimeError("注入失败")
        emit("inject", rc=rc, message="注入完成")
        if rc == 0:
            emit("status", message="拓展菜单已注入：MENU → 第7类")
        time.sleep(1.2)
        try:
            tail = rpc.sh("/bin/busybox tail -c 6000 /tmp_bt/addon.log", timeout=10)
            emit("log", message=tail[-6000:])
            for key in ("SDK_DUAL_PAYLOAD_OK", "SDK_DUAL_HOOKS", "SDK_LUT_READY", "SDK_BULB14_READY", "SDK_STAPLE_READY"):
                hits = [ln for ln in tail.splitlines() if key in ln]
                if hits:
                    emit("log", message=hits[-1])
        except Exception:
            pass
        return 0 if rc == 0 else 1
    finally:
        rpc.close()


def quit_module(host, port, recover=False):
    rpc, pid = connect(host, port, allow_recover=recover)
    try:
        rpc.sh(": > /tmp_bt/addon_quit", timeout=5)
        emit("status", message="已发送卸载请求")
    finally:
        rpc.close()
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--detect", action="store_true")
    ap.add_argument("--inject", action="store_true")
    ap.add_argument("--quit", action="store_true")
    ap.add_argument("--recover", action="store_true",
                    help="on stale camera handle, try Parallels USB attach + bridge restart (explicit actions only)")
    ns = ap.parse_args()
    try:
        if ns.inject:
            return inject(ns.host, ns.port, ns.recover)
        if ns.quit:
            return quit_module(ns.host, ns.port, ns.recover)
        return detect(ns.host, ns.port, ns.recover)
    except BridgeConnectError as exc:
        emit("error", kind="connect", message=f"{type(exc).__name__}: {exc}",
             trace=traceback.format_exc()[-3000:])
        return 1
    except Exception as exc:
        emit("error", kind="operation", message=f"{type(exc).__name__}: {exc}",
             trace=traceback.format_exc()[-3000:])
        return 1


if __name__ == "__main__":
    sys.exit(main())
