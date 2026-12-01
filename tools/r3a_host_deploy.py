#!/usr/bin/env python3
"""Host-side deploy orchestrator for the VM terminal RPC bridge (A7R3A).

The VM keeps the camera in service mode and offers shell/file RPC on TCP 9999.
This script imports the repo deploy logic on the host (where Zig is available),
builds all ptrace/mmap/dlopen helpers locally, and drives the camera through the
bridge. Only /tmp_bt (tmpfs) is written on the camera.
"""
from __future__ import annotations
import argparse, base64, io, json, socket, struct, sys, time
from pathlib import Path

WS = Path(__file__).resolve().parents[2]
REPO = WS / "repos/a7r3-ram-extension-menu"
TOOLS = REPO / "tools"
sys.path.insert(0, str(TOOLS))

def _clean_terminal(text: str, cmd: str = "") -> str:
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
    def __init__(self, host, port=9999, timeout=30):
        self.sock = socket.create_connection((host, port), timeout=timeout)
    def _call(self, obj, timeout=60):
        data = json.dumps(obj).encode()
        self.sock.settimeout(timeout)
        self.sock.sendall(struct.pack(">I", len(data)) + data)
        hdr = self.sock.recv(4)
        if len(hdr) < 4:
            raise RuntimeError("RPC closed")
        n = struct.unpack(">I", hdr)[0]
        buf = b""
        while len(buf) < n:
            part = self.sock.recv(n - len(buf))
            if not part:
                raise RuntimeError("RPC short read")
            buf += part
        return json.loads(buf.decode())
    def sh(self, cmd, timeout=30):
        last = None
        for _attempt in range(3):
            r = self._call({"op": "sh", "cmd": cmd, "timeout": timeout}, timeout=max(30, timeout + 15))
            if r.get("ok"):
                return _clean_terminal(r["out"], cmd)
            last = r.get("err")
            if "Timeout" not in str(last) and "GenericUsb" not in str(last):
                break
            time.sleep(1)
        raise RuntimeError(f"remote sh failed: {last}")
    def write(self, path, data):
        import hashlib
        r = self._call({"op": "write", "path": path, "data_b64": base64.b64encode(data).decode(),
                        "md5": hashlib.md5(data).hexdigest()}, timeout=120)
        if not r.get("ok"):
            raise RuntimeError(f"remote write failed: {r.get('err')}")
        return r
    def read(self, path, max_bytes=1 << 20):
        r = self._call({"op": "read", "path": path, "max": max_bytes}, timeout=60)
        if not r.get("ok"):
            raise RuntimeError(f"remote read failed: {r.get('err')}")
        return base64.b64decode(r["data_b64"])
    def close(self):
        try: self._call({"op": "close"}, timeout=10)
        except Exception: pass
        try: self.sock.close()
        except Exception: pass

class Backend:
    def __init__(self, rpc):
        self.rpc = rpc
        self.sh = rpc.sh
    def writeFile(self, path, fileobj):
        import hashlib, time
        data = fileobj.read() if hasattr(fileobj, "read") else bytes(fileobj)
        want = hashlib.md5(data).hexdigest()
        last = None
        for _ in range(3):
            self.rpc.write(path, data)
            try:
                got = self.sh(f"/bin/busybox md5sum {path}", timeout=10)
            except Exception as exc:
                last = exc
                continue
            if want in got:
                return
            last = RuntimeError(f"md5 mismatch {path}: {got!r}")
            time.sleep(0.05)
        raise last
    def readFile(self, path, fileobj):
        fileobj.write(self.rpc.read(path))


def read_remote_hex(rpc, path, max_bytes=1 << 20):
    out = rpc.sh(f"/bin/busybox xxd -p -c 64 {path}", timeout=20)
    toks = []
    for line in out.replace("\r", "\n").splitlines():
        st = line.strip()
        if st and all(c in "0123456789abcdefABCDEF" for c in st):
            toks.append(st)
    data = bytes.fromhex("".join(toks))
    return data[:max_bytes]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="10.211.55.5")
    ap.add_argument("--port", type=int, default=9999)
    ap.add_argument("--so", type=Path, default=WS / "a7r3/work/build/benign_probe.so")
    ap.add_argument("--pid", type=int, default=155)
    ap.add_argument("--report", type=Path, default=None)
    ap.add_argument("--close-bridge", action="store_true")
    args = ap.parse_args()

    import deploy_ram
    deploy_ram.require_usb_runtime = lambda: None  # camera is behind the VM RPC

    rpc = Rpc(args.host, args.port)
    print("[*] bridge:", rpc._call({"op": "ping"}))
    backend = Backend(rpc)
    try:
        rc = deploy_ram.cmd_deploy(backend, rpc.sh, args.so, False, force=True, expected_pid=args.pid)
        print("[*] cmd_deploy rc=", rc)
        # Try to read common reports.
        for name in ("benign.bin", "a7glob.bin", "addon.log"):
            try:
                data = read_remote_hex(rpc, f"/tmp_bt/{name}")
                print(f"[+] /tmp_bt/{name}: {len(data)} bytes")
                if args.report and name == "benign.bin":
                    args.report.write_bytes(data)
                if name.endswith(".bin"):
                    print(data[:64].hex())
                else:
                    print(data.decode("utf-8", "replace")[-2000:])
            except Exception as exc:
                print(f"[!] read {name}: {exc}")
    finally:
        if args.close_bridge:
            rpc.close()
        else:
            try: rpc.sock.close()
            except Exception: pass

if __name__ == "__main__":
    main()
