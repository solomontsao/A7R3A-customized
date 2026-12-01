# D — `tools/deploy_ram.py` A7R3A / macOS 注入前审计

日期：2026-11-26　审计对象：`repos/a7r3-ram-extension-menu`，分支 `feat/a7r3a-offsets`（HEAD `7e35346`），目标 ILCE-7RM3A firmware 1.00 build `37161_01.2021032401`。
方式：只读检查本地文件 + 只读本机依赖探测（import / dlopen / ctypes / PEP 环境查询）；**本审计没有连接相机、没有执行任何 USB/相机/部署命令、没有改仓库源码**。
输入证据：
- 仓库：`tools/deploy_ram.py`、`tools/ram_loader/*.py`、`docs/ARCHITECTURE.md`、`docs/FIRMWARE_OFFSETS_V310.md`
- PMCA：`repos/Sony-PMCA-RE`（master `a82f5ba`，2022-08-18）
- A7R3A 运行时事实：`a7r3/work/r3a-inject/LEAD-terminal-result.md`（Parallels Ubuntu VM 内服务终端只读探测，2026-11-26）与 `a7r3/work/r3a-libs/*`（`B-offsets.md`、`STEP1-REPORT.md`、`PORT-STATUS.md`）
- 主机：macOS 15.4.1 arm64；`a7r3/tools/zigvenv` = Python 3.15（含 pyusb 1.3.1、libusb_package 1.0.30.1、keystone-engine 0.9.2、ziglang 0.17.1、pycryptodomex、tlslite-ng、pyelftools）

## 0. 结论速览（Top blockers）

| # | 严重度 | 问题 | 证据 | 影响 |
|---|--------|------|------|------|
| B1 | **阻断（仅 macOS 本机）** | `keystone-engine` 在本机 arm64 不可用：venv 内只有纯 Python 文件、无 `libkeystone.dylib`；PyPI 唯一 mac wheel 是 x86_64；uv 从源码产出的 arm64 wheel 也只有 py 文件；本机无 cmake | `keystone_engine-0.9.2.dist-info/RECORD` 无 dylib；`file libusb-1.0.dylib`=arm64；`~/.cache/uv/.../keystone_engine-0.9.2-py2.py3-none-macosx_11_0_arm64.whl` 内无 dylib；`import keystone` → venv: `No module named 'distutils'`，系统 py3.15: `ERROR: fail to load the dynamic library` | `deploy_ram.py` L39–46 置 `_HELPER_IMPORT_ERR` → L569 `require_usb_runtime()` 立即失败；即使绕过，`cmd_deploy` L466 导入 `build_ram_tools` 也失败 |
| B2 | 阻断（仅 macOS 本机） | `pmca.commands.usb` / `pmca.platform.backend.senser` 在本机 venv 无法导入：`AxmlParserPY` 安装残缺（缺 `typeconstants`、`stringblock`） | 实测 `from pmca.commands.usb import ...` → `ModuleNotFoundError: No module named 'typeconstants'`（`pmca/apk/__init__.py`→`axmlparserpy.axmlprinter`）；`pmca.platform.backend.senser` → `No module named 'stringblock'` | `_USB_IMPORT_ERR` 置位 → L105/L569 `require_usb_runtime` 失败 |
| B3 | **阻断（macOS 本机）** | pyusb 默认找不到 libusb：`ctypes.util.find_library('usb-1.0')` 返回 `None`，brew libusb 未安装；PMCA `_listDevices` 调 `usb.core.find(...)` 不传 backend | 实测 find_library=None；`usb.backend.libusb1.get_backend(find_library=libusb_package.find_library)` 可成功构造 backend | 首次枚举即 `NoBackendError` → `getDevice` 失败 → L290–293 报 “枚举 Sony 设备失败”；`diagnose_sony_usb_state` 也会误报 “brew install libusb” |
| B4 | 阻断（A7R3A） | `im.elf` PID 检查硬编码 158，A7R3A 实测 **155** | LEAD-terminal-result.md；`deploy_ram.py` L419–422 | 未打补丁时必须 `--force`；否则 L569 之后在 L477 失败（失败点在写 `/tmp_bt` 之前，**不会触碰 Flash**） |
| B5 | 阻断（A7R3A，除非 remount 成功） | `/tmp_bt` 仅 **1 MiB** tmpfs，而 L430 `mount -o remount,size=16M /tmp_bt` 的结果未校验；`need_kb = len(so)//1024 + 1024` 恒 > 1024 | LEAD-terminal-result.md；`deploy_ram.py` L426–442 | 即使 100 KB 的 `.so`，`check_tmpbt_space` 也会报空间不足。**决定性只读探测项**：remount 是否被允许（RAM-only，不写 Flash） |
| B6 | 阻断（macOS 本机，未验证） | macOS 无 Sony kext，`importDriver(None)` 回退 libusb；PMCA `UsbBackend` 从不 `claim_interface`（仅 Windows/Linux 习惯）；`read_service_host.py` 等已知可用脚本都显式 claim | `pmca/usb/driver/generic/libusb.py` L51–99（无 claim）；`pmca/usb/driver/osx.py` `isMscDriverAvailable()` 实测 False（macOS 15.4.1 无崩溃）；`a7r3/READONLY-LINUX.md` 明示 macOS 不能 claim MSC | 服务模式（0x0336，vendor-specific）本机 claim 未实测；若失败，本机无法 I/O。**本轮只读终端探测就是这一项的 gate** |
| B7 | 环境（macOS 本机） | `deploy_ram.py` 需用 `a7r3/tools/zigvenv/bin/python` 运行；系统 `python3` 缺 PMCA/keystone 依赖 | 实测系统 py3.15 无 ecdsa/asn1crypto/tlslite/Cryptodome | 用错解释器会在 `require_usb_runtime` 报依赖缺失 |
| B8 | 流程 | 仓库无 `build/`，默认 `--so build/demo_native_tab7_ram.so` 不存在；`build_addon.py` 需要 `clang`+`ld.lld`，本机无 `ld.lld`（brew llvm 未装） | `ls build` = 不存在；`which ld.lld` 空；`resolve_llvm_bin()`（`tools/build_addon.py` L36–52） | 部署前必须先产出合法 ARM32 ET_DYN；建议先用 zig 编译的 no-op `.so` 验证注入链，勿直接注入 WIP tab7（`PORT-STATUS.md`：VU2 root/ProcMgr/常量仍为 0，**不可运行**） |

已**不成立**的担忧（无需改）：
- `REQUIRED_IM_LIBS` 六项在 A7R3A `im.elf` maps 中全部存在（lead 探测：viewUnified2/libObj/libc/libdl/libBizFw/libInfraFsys 均 ✅）→ L480 检查通过。
- libdl `dlopen 0xBB1 / dlerror 0xDED`（已入分支）、libc SVC `0x24F78` 不变（`B-offsets.md` §3/§4）→ L81–83 **不需要再改**。
- 机型字符串：`ILCE-7RM3A`.upper() 包含 `ILCE-7RM3` → 若 PMCA 提供 `getModel` 则**不会拦截**；但当前 PMCA（`a82f5ba`）的 `SonySenserCamera` **根本没有 `getModel`**（`grep` 全仓无此定义），故 `check_camera_model` 是**静默 no-op**（L164–166 `getattr(..., None)` 后直接 return）。即：既不会拦 A7R3A，也没有任何固件/机型安全门 —— 不能靠它区分 7RM3/7RM3A/其它固件。

## 1. 逐项 prerequisite / check 审计

### 1.1 `require_usb_runtime()`（L99–109）
- 顺序：先查 `_HELPER_IMPORT_ERR`（keystone 链）→ 再查 `_USB_IMPORT_ERR`（pmca 链）。本机 venv 两者都会触发（B1、B2）。
- 失败信息把 keystone 缺失说成 “请安装 requirements”，把 pmca 失败说成 “克隆 Sony-PMCA-RE 并配置 A7R3_PMCA_DIR”；而 `repos/Sony-PMCA-RE` 已存在且 `sys.path` 会自动加入（L26–35：`SDK_DIR.parent/"Sony-PMCA-RE"` = `repos/Sony-PMCA-RE` ✅），真实原因是 AxmlParserPY 依赖残缺 + keystone 无 arm64 原生库。诊断文案会误导。
- 另：`_USB_IMPORT_ERR` 是模块级捕获，`SonySenserAuthDevice.stop = lambda self: None`（L64，防退出时停 USB 控制器）只在导入成功时生效。

### 1.2 `open_usb_drivers()` / `importDriver(None)` on darwin（L182–202）
- `sys.platform=="darwin"` 时直接 `return importDriver(None)`（L202）。PMCA 行为（`pmca/commands/usb.py` L133–172）：darwin 先试 `from ..usb.driver.osx import isMscDriverAvailable`；本机实测 `False`（未装 Sony DriverLoader kext）→ 打印 “Native driver not installed” → 回退 3 个 libusb context（MSC/MTP/vendor-specific）。**不会崩**，但随后：
  - 无 Sony kext：MSC 通道在 macOS 不可用（`a7r3/READONLY-LINUX.md`：`libusb_claim_interface` 被 `IOUSBMassStorageDriver` 拒绝，control request `Access denied/Pipe error`）。所以 **macOS 本机必须先把相机外部切到服务模式 054c:0336**，不能在 deploy 里走 MSC→Senser 切换。
  - `importDriver(None)` 返回的 `UsbDriverList` 是 context manager，`with` 语义 OK（L573）；`__exit__` 不会 detach（`BaseUsbContext.__exit__` pass）。
- B3：真正卡住的是下一步 `_listDevices` 的 `usb.core.find` 无 backend。

### 1.3 `diagnose_sony_usb_state()`（L205–283）
- 同样 `usb.core.find` 无 backend → 返回 “无法扫描 libusb 设备 (NoBackendError)… macOS 请确认已执行 brew install libusb”。本机 brew libusb 不存在（注入器实际可用的是 `libusb_package/libusb-1.0.dylib`，且它是 arm64-only，走 Rosetta 也不行）→ 该 hint 会把排查引向错误方向（B3）。
- 若扫描成功而相机在 MSC：会建议 diskutil/kext（对 A7R3A 服务模式工作流无意义，因为根本不该在 macOS 上碰 MSC）。

### 1.4 `check_camera_model()`（L161–179）
- **当前 PMCA 下完全 no-op**：`SonySenserCamera`（`pmca/usb/sony.py` L939）无 `getModel`；`getattr` → `None` → `return`。所以 A7R3A 不会被拦（符合“能部署”目标），但也**没有任何机型/固件校验**。
- 若换成上游未来 PMCA（假设新增 `getModel`）：`"ILCE-7RM3" not in model_str.upper()` 对 `"ILCE-7RM3A"` 为 False → 通过。即 substring 语义会把 A7R3A **当作 A7R3 家族放行**，无法区分 7RM3 v3.10 / 7RM3A 1.00 —— 而本仓库偏移表只对 A7R3A 新表有效，故这是“该拦未拦”的隐患。
- 另有小 bug：`str(model_info or "")` 若 `getModel` 返回 namedtuple/对象，字符串形如 `CameraInfo(...)`，子串判断可能意外失败（未来版本）。
- 建议（P7，推荐非必须）：用 `/version.txt` 的 build 串做真实门禁（A7R3A=`37161_01.2021032401`，A7R3 v3.10=`37113_08.2019110603`），见 §2 P7。

### 1.5 `im.elf` PID==158（L408–423）
- 依次检查：`pidof im.elf` 必须恰好 1 个数字 token；`/proc/<pid>/comm` 必须 == `im.elf`；`pid != 158 and not force` → raise。
- A7R3A 实测 PID **155**（comm=im.elf 已确认）→ 不 patch 就必失败。失败发生在 `check_tmpbt_space` 之后、任何 `.so` 上传之前（L477），**只读安全**。
- `--force`（L566）只 bypass：PID 158（L419）、缺库（L481）、机型（L175，已是 dead code）。**不 bypass**：`/tmp_bt` tmpfs 校验（L428）、ELF32/ARM/ET_DYN 校验（L472）、libc/libdl base 必须存在（L486–489）、mmap 返回地址校验（L525）、31 槽位防覆写（L510–519）、dlopen NULL 检查（L546–547）。→ 在 A7R3A 上 `--force` 若仅用于 PID，flash-zero 安全边界不变；但补丁后应不再需要它。

### 1.6 `REQUIRED_IM_LIBS`（L89–96、L480–484）
- 六项：libc、libdl、libObj、viewUnified2、libBizFw、libInfraFsys。A7R3A 实测 **全部映射**（maps 42,536 B）→ 该检查通过。`parse_map_rx_base` 要求 `parts[1]=="r-xp"` 且末字段以库名结尾；A7R3A 的库路径为 `/lib/...`、`/usr/lib/...`，后缀匹配成立。若 maps 条目带 ` (deleted)` 则会误报缺库 —— 探测时抓原始行留档即可。

### 1.7 `terminal_shell.py` / Senser 终端 guard 假设
- 已知：A7R3A 服务终端在 Parallels Linux VM 内可用（lead 探测成功）；PMCA 协议层 `SonySenserDevice.readTerminal/writeTerminal`（`pmca/usb/sony.py` L878–888）走 ep=1、0x40 分块；`SonySenserCamera.setTerminalEnable`（L1031）成功。
- `terminal_shell.shell_command`（L22–65）假设：BusyBox/ash 回显、随机 echo 标记、`dev.readTerminal()` 非阻塞、15s 默认超时、失败时抛 `TimeoutError`。风险点：
  1. PMCA `readTerminal` 把 `GenericUsbException` 吞成 `b''`（`sony.py` L878–884）→ USB 抖动会表现为静默超时而非明确错误；
  2. 无响应长度上限（host 内存，无 Flash 风险）；
  3. 命令注入面：所有路径都走固定模板 + `validate_tmpbt_path` 正则（L88、L112–118），无用户可控 shell 拼接风险可接受；
  4. 长命令（`mount -o remount`、`df`、`md5sum` 4 MB）可能超过 15s → 探测阶段需实测耗时；
  5. 依赖 root shell（mount remount、`/proc/<pid>/mem` 写入、ptrace）——探测时用 `id`/`/proc/self/status` 确认 uid=0。
- “BoundedSenser” 相关：`sendSenserPacket` 的 `SenserMinSize` 分支按 PID 0x0336 走（A7R3A 同为 0336 ✅）；`SenserChunkSize=0x8000`、`SenserMaxSize=0x100000`；A7R3A 认证已实测成功（库文件就是经 Senser `readFile` 拉回的），无需改。

### 1.8 `/tmp_bt` tmpfs 检查（L426–442）
- A7R3A 实测 `/tmp_bt` = tmpfs rw **1 MiB**（与 R3 一致由 init 挂载；JIT 上下文亦见 1 MiB）。
- 检查顺序：`grep ' /tmp_bt ' /proc/mounts` → 必须 `tmpfs`（通过）；`mount -o remount,size=16M /tmp_bt` → **返回值未校验**；`df -k` 解析第 4 列 avail；`need_kb = len(so)//1024 + 1024`。
- 因 1 MiB 时 avail≈1024 KB < need_kb（任何非空 so 均 >1024）→ **若 remount 未生效，必然失败**。remount 是 RAM-only 挂载选项，不写 Flash；属于唯一允许的“非只读”探测动作（可 remount 回 1024k）。
- 另注意：`/tmp` 是 vfat（nflasha10，**Flash**），本仓库所有写操作必须限于 `/tmp_bt`；路径正则 + tmpfs 校验是 flash-zero 的核心保险，补丁不得放宽。

### 1.9 其他 check（均通过或仅提示）
- L130–158 `validate_arm32_shared_elf`：ELF32 LE、ET_DYN、EM_ARM、4 KB–4 MB —— 对 zig/clang 产出的 ARM `.so` 适用；`build/` 缺失时 `--so` 校验直接失败（需先构建，见 B8）。
- L361–375 `upload_tmpbt`：MD5 双端校验 + `chmod 700`，仅 `/tmp_bt` 正则；需要相机端 `busybox md5sum/chmod`（探测确认）。
- L400–405 `parse_map_rx_base`：需 `r-xp` 行；A7R3A 待抓原始 maps。
- L445–453 `parse_syscall_result`：依赖远程 ELF 打印 `8hex SVC_RC_0`；由 `build_remote_svc_elf`/`hex_out` 生成，逻辑与 A7R3 相同。
- L464–558 `cmd_deploy`：`mmap2` 64 KB RWX、stub 页、`cacheflush`、ptrace 注入 dlopen、munmap 清理 —— 与 R3 v3.10 同一套；`alloc_base>=0xBF000000` 拒绝，A7R3A 用户态地址空间应一致（探测时记录 mmap 返回值）。
- L561–598 `main`：`deploy/open/status/quit` 四个动作；`open/status/quit` 也走 `require_usb_runtime`（同样受 B1/B2 影响）。

## 2. 最小补丁集（保持 flash-zero 安全；不修改已对齐的 libdl 偏移）

> 下列为建议补丁（**未施加**；本审计未改仓库源码）。P1–P5 为“可在 macOS 本机部署”的最小集；P6 视 remount 探测结果；P7 推荐。所有补丁不得放宽 `/tmp_bt` 与路径校验。

### P1 — 绕过 PMCA 残缺可选依赖（`tools/deploy_ram.py`，须在 L48 `try:` 之前插入）

```python
# --- A7R3A/macOS 兼容：本机 venv 的 AxmlParserPY 缺 typeconstants/stringblock，
# 而 deploy 路径完全不用 APK 功能。导入 pmca 前先注入占位模块，避免 _USB_IMPORT_ERR。
import types as _types


def _install_pmca_optional_stubs() -> None:
    if "typeconstants" in sys.modules:
        return

    class _AXMLParser:  # 仅占位，APK 相关入口不会在 deploy 路径被调用
        def __init__(self, *args, **kwargs):
            raise NotImplementedError("APK parsing is not available in deploy_ram")

    class _AXMLPrinter(_AXMLParser):
        pass

    for _name, _attrs in (
        ("typeconstants", {}),
        ("stringblock", {}),
        ("axmlparser", {"AXMLParser": _AXMLParser}),
        ("axmlparserpy", {"__path__": []}),
        ("axmlparserpy.axmlprinter", {"AXMLPrinter": _AXMLPrinter}),
    ):
        _mod = _types.ModuleType(_name)
        for _k, _v in _attrs.items():
            setattr(_mod, _k, _v)
        sys.modules.setdefault(_name, _mod)


_install_pmca_optional_stubs()
```
验证：施加后 `from pmca.commands.usb import UsbDriverList, getDevice, importDriver, listDevices` 与 `from pmca.platform.backend.senser import SenserPlatformBackend` 在 venv 内均可导入（本机已实测 OK）。

### P2 — macOS 显式 libusb backend（L79 之后插入；L182 与 L205 调用）

```python
_USB_BACKEND = None


def _install_libusb_backend() -> None:
    """让 pyusb 使用 zigvenv 内的 libusb-1.0.dylib（本机无 brew libusb）。"""
    global _USB_BACKEND
    if _USB_BACKEND is not None or sys.platform != "darwin":
        return
    try:
        import functools
        import usb.core
        import usb.backend.libusb1
        import libusb_package

        backend = usb.backend.libusb1.get_backend(find_library=libusb_package.find_library)
        if backend is None:
            return
        _USB_BACKEND = backend
        _orig_find = usb.core.find
        usb.core.find = functools.partial(_orig_find, backend=backend)
    except Exception as exc:  # pragma: no cover - 诊断输出
        print(f"[!] macOS libusb backend 初始化失败: {exc}", file=sys.stderr)
```
并：
- L184 `require_usb_runtime()` 后加 `_install_libusb_backend()`（`open_usb_drivers` 内第一行）；
- L207 `diagnose_sony_usb_state` 内 `import usb.core` 前加 `_install_libusb_backend()`。

### P3 — macOS claim 服务接口 + 明确拒绝 MSC 路径（L286–358）

L293 `if not dev: raise ...` 之后插入 helper 调用；新增：

```python
def _claim_service_interface(dev) -> None:
    """macOS: libusb 必须在服务模式接口 0 上显式 claim 后才能做 bulk 传输。"""
    if sys.platform != "darwin":
        return
    try:
        import usb.util

        usb_dev = dev.driver.backend.dev  # SonySenserDevice -> GenericUsbDriver -> UsbBackend -> pyusb Device
        usb.util.claim_interface(usb_dev, 0)
    except Exception as exc:
        raise RuntimeError(
            f"macOS 无法 claim Service Mode 接口 0 ({exc})。"
            "请确认相机已外部切换到 054c:0336 服务模式，且未被其它进程/虚拟机占用。"
        ) from exc
```
- 在 `if isinstance(dev, SonySenserDevice):` 分支（L301）**第一行**（两个子路径之前）调用 `_claim_service_interface(dev)`；
- 在 `if isinstance(dev, SonyMscExtCmdDevice):`（L322）开头加 macOS 守卫：
```python
        if sys.platform == "darwin":
            raise RuntimeError(
                "macOS 无法 claim Mass Storage 接口（IOUSBMassStorageDriver 占用）。"
                "请先在其它主机/相机制造商工具将相机切到 054c:0336 服务模式，再在本机重试。"
            )
```
说明：`read_service_host.py` / UTM guest 脚本均显式 `usb.util.claim_interface(dev, 0)` 后才建立 `GenericUsbDriver`，本补丁与之对齐。若 P3 实测失败（即 macOS 不能 claim 0336），则退化方案 = 在已证明可用的 Parallels/UTM Linux VM 内跑 deploy（该 VM 已证明 USB 通路；此时 P2/P3 可跳过，但 B1 keystone 仍需 P5）。

### P4 — PID 改为可配置，A7R3A 默认 155（L81–83 附近 + L408–423）

```python
# A7R3 v3.10 常规启动为 158；A7R3A 1.00 只读实测为 155，可被环境变量覆盖。
EXPECTED_IM_PID = os.environ.get("A7R3_IM_PID", "155").strip()
```
L419 改为：
```python
    if EXPECTED_IM_PID and pid != int(EXPECTED_IM_PID) and not force:
        raise RuntimeError(
            f"非预期的 im.elf PID={pid} (期望 {EXPECTED_IM_PID}；A7R3 v3.10 常为 158、A7R3A 1.00 实测 155)。"
            "PID 每次开机可能变化：可用 A7R3_IM_PID=<pid> 覆盖，或在确认 /proc/<pid>/comm=='im.elf' 后传 --force。"
        )
```
（`pidof` 唯一性 + comm 校验保留，是真正的目标进程保护；155 只是针对性配置。`.env.local` 可写 `A7R3_IM_PID=155`。）

### P5 — keystone → zig 汇编后端回退（macOS 本机唯一可行的 keystone 替代；已在本机验证可行性）

新增 `tools/ram_loader/asm_backend.py`：

```python
#!/usr/bin/env python3
"""ARM32 汇编后端：优先 keystone，缺失时使用 ziglang 自带 clang+ld.lld。"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _keystone_asm(src: str, base: int) -> bytes | None:
    try:
        from keystone import KS_ARCH_ARM, KS_MODE_ARM, Ks
    except Exception:
        return None
    try:
        return bytes(Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, base)[0])
    except Exception:
        return None


def _zig_cmd() -> list[str] | None:
    try:
        import ziglang  # noqa: F401
        return [sys.executable, "-m", "ziglang"]
    except Exception:
        zig = shutil.which("zig")
        return [zig] if zig else None


def _zig_asm(src: str, base: int) -> bytes:
    zig = _zig_cmd()
    if zig is None:
        raise RuntimeError("keystone 不可用且未找到 ziglang（pip install ziglang 或删除 keystone 补丁）")
    with tempfile.TemporaryDirectory(prefix="r3asm_") as td:
        td = Path(td)
        asm, obj, elf = td / "a.s", td / "a.o", td / "a.elf"
        asm.write_text(src, encoding="utf-8")
        subprocess.run(zig + ["cc", "-target", "arm-linux-gnueabi", "-c", str(asm), "-o", str(obj)],
                       check=True, capture_output=True, text=True)
        subprocess.run(zig + ["ld.lld", "-Ttext", f"0x{base:x}", "-e", f"0x{base:x}",
                              "--no-dynamic-linker", "-o", str(elf), str(obj)],
                       check=True, capture_output=True, text=True)
        from elftools.elf.elffile import ELFFile
        with elf.open("rb") as f:
            sec = ELFFile(f).get_section_by_name(".text")
            if sec is None or sec["sh_addr"] != base:
                raise RuntimeError(f"zig asm: .text 布局偏移不符 (base={base:#x})")
            return sec.data()


def assemble_arm(src: str, base: int) -> bytes:
    code = _keystone_asm(src, base)
    return code if code is not None else _zig_asm(src, base)
```
三处 builder 修改（把模块级 keystone 导入改为后端导入；所有 `Ks(...).asm(src, base)` 换成 `assemble_arm(src, base)`）：
- `tools/ram_loader/build_ram_tools.py` L44–50 → `from ram_loader.asm_backend import assemble_arm`（同文件已有 ram_loader 导入回退惯例，可 `try: from ram_loader... except ImportError: from asm_backend import ...`）；L650、L687–688、L860。
- `tools/ram_loader/build_mem_writer.py` L23–29（同上）；L412。
- `tools/ram_loader/build_show_hex.py` L23–29；L274。

本机可行性证据（离线，无相机）：本审计用 `python -m ziglang cc -target arm-linux-gnueabi -c a.s -o a.o` + `python -m ziglang ld.lld -Ttext 0x10100 -e 0x10100 --no-dynamic-linker -o a.elf a.o`，从 `.text` 提取字节并用 capstone 反汇编，`ldr`/`bl`/`.ltorg` 字面池/绝对地址全部正确解析（LLD 22.1.8）。注意点：`-Ttext`/`-e` 用 LLD 而非 `zig cc` 链接器参数（zig cc 报 `unsupported linker arg: -Ttext`）；不得使用 `-march=armv7-a`（zig cc 报 CPU 列表错误），默认 target 即可；`build_dlopen_stub_bytes` 依赖 `bkpt` 字节查找，需离线断言 `len(code)<=0x100` 且 `bkpt_off%4==0`（builder 已有检查）。
验收（离线即可）：生成全部 helper ELF 后用 `file`/`readelf` 核对 ELF32 ARM ET_EXEC、`e_entry==0x10100`、`.text` 非空；`python -c` 调 `build_remote_svc_elf(155, ...)`/`build_dlopen_stub_bytes(...)` 不抛异常；对比 keystone 输出可从 R3 旧构建物（若有）或语义反汇编确认。

### P6 — `/tmp_bt` 1 MiB（条件补丁，仅当 remount 探测失败时）

若 `mount -o remount,size=16M /tmp_bt` 在 A7R3A 服务终端被拒绝，则：
- L438 `need_kb = (need_bytes // 1024) + 1024` → `(need_bytes // 1024) + int(os.environ.get("A7R3_TMPBT_RESERVE_KB", "256"))`；
- 保持 fail-closed：`avail_kb < need_kb` 仍 raise；并额外打印 remount 命令输出（`sh("mount -o remount,size=16M /tmp_bt 2>&1 || true")`）以便定位。
- 前提：目标 `.so` + 6 个 helper 总大小 < ~0.75 MiB（helpers 预计 <10 KB；tab7 插件未构建，需实测）。**不推荐**长期依赖 1 MiB 通道。

### P7 — 真实机型/固件门禁（推荐，替换 dead `check_camera_model` 语义）

`check_camera_model` 增加 `sh` 参可传入或在 `ensure_service_terminal` 内新增：

```python
EXPECTED_FW_BUILD = os.environ.get("A7R3_FW_BUILD", "37161_01.2021032401").strip()


def check_camera_version(dev, force: bool = False) -> None:
    """用 /version.txt 的 build 串区分 A7R3 v3.10 与 A7R3A 1.00（PMCA 无 getModel）。"""
    try:
        ver = shell_command(
            dev,
            "/bin/busybox cat /version.txt 2>/dev/null || /bin/busybox cat /usr/version.txt 2>/dev/null",
            timeout=5,
        ).strip()
    except Exception as exc:
        if force:
            return
        raise RuntimeError(f"无法读取相机 /version.txt 以校验固件 ({exc})") from exc
    print(f"[*] 相机 build: {ver!r}")
    if EXPECTED_FW_BUILD and EXPECTED_FW_BUILD not in ver and not force:
        raise RuntimeError(
            f"固件 build 校验未通过: {ver!r} (期望 {EXPECTED_FW_BUILD})。"
            "A7R3 v3.10 = 37113_08.2019110603，A7R3A 1.00 = 37161_01.2021032401；如确需实验请传 --force。"
        )
```
调用点：`ensure_service_terminal` 里把三处 `check_camera_model(...)` 改成 `check_camera_version(dev, force=force)`（或两者都调）。

### 不修改项（明确保留）
- `LIBC_SVC_OFF = 0x00024F78`（A7R3A 实测同址，`B-offsets.md` §3）
- `LIBDL_DLOPEN_OFF = 0x00000BB1`、`LIBDL_DLERROR_OFF = 0x00000DED`（分支已改，`B-offsets.md` §4；Thumb 位为奇数，`blx` 自动切换）
- `/tmp_bt` tmpfs 硬校验、路径正则、ELF 校验、31 槽位、mmap 范围、dlopen NULL 检查（flash-zero 边界）

## 3. 注入前必须只读验证的清单（macOS 本机 / 或 Linux VM 通用）

1. **服务终端可达**：`setTerminalEnable(True)` 后 `shell_command("echo PING")` 有回显（VM 已 PASS；macOS 本机待 PASS——即 B6 gate）。
2. `pidof im.elf` 唯一且 `/proc/<pid>/comm == "im.elf"`（A7R3A=155；每次开机复测）。
3. `cat /proc/<pid>/maps` **原文落盘**：核对 6 个 `REQUIRED_IM_LIBS` 均为 `r-xp` 且无 `(deleted)`；记录 `libc-2.11.2.so`、`libdl-2.11.2.so` 的 base（用于确认 `base+0x24F78 % 4 == 0`、libdl base 4 字节对齐）。
4. `cat /proc/mounts` 原文：确认 `/tmp_bt` 行含 `tmpfs`、`rw`、无 `noexec`；`df -k /tmp_bt` 记录可用 KB。
5. **remount 测试（RAM-only，可复原）**：`mount -o remount,size=16M /tmp_bt; df -k /tmp_bt`；随后可 `mount -o remount,size=1024k /tmp_bt` 复原。失败 → 触发 P6。
6. `id` / `cat /proc/self/status`：确认服务 shell uid=0（mount/ptrace 前提）。
7. BusyBox applet 验证：`/bin/busybox md5sum`、`pidof`、`grep`、`df`、`mount`、`chmod`、`tail`、`cat` 均存在（deploy 直接依赖）。
8. `/version.txt` 内容 = `37161_01.2021032401`（P7 门禁）。
9. USB endpoint 形态（macOS 本机）：`054c:0336` 的 interface 0 有 ≥2 个 bulk IN / ≥2 个 bulk OUT（`SonySenserDevice.readTerminal/writeTerminal` 用 ep=1）；claim 后可做一次无副作用 vendor `StartSenser`+auth？(auth 已由库拉取证明可行，只读)。
10. 目标 `.so`：`build/` 缺失 → 先构建；确认 ELF32 ARM ET_DYN、大小 < MAX(4 MiB)、且 ≤ 可用 `/tmp_bt`（remount 后 16 MiB 无压力）。**先注入 zig/clang 构建的 no-op `.so`** 验证注入链，再考虑 WIP tab7。

## 4. 风险清单（含本轮未解决项）

| 风险 | 说明 | 缓解 |
|---|---|---|
| dlopen stub 偏移 | `0xBB1`/`0xDED` 来自 `B-offsets.md`（`.rel`/`.dynsym` 双证，置信 1.00）；若 A7R3A 运行库与拉取文件 SHA 不一致（版本被替换）则错位 | 探测时 `busybox md5sum /lib/libdl-2.11.2.so` 与 `work/r3a-libs` SHA 对比（`703d7586…`、`2b294f4c…`） |
| ARM/Thumb | 目标函数地址奇数 = Thumb；stub 为 ARM 态，`blx r3` 依赖 bit0 切换；ptrace 设 CPSR 清 T 位（bic `0x0600fc20`）正确 | 保留现有 builder 的 `bkpt%4==0` 检查；离线反汇编验证 stub |
| dlopen ABI | 在 ptraced 主线程上注入执行 `dlopen(path, RTLD_NOW=2)`；loader 锁若被其它线程持有可能死锁/超时；`RTLD_NOW` 要求 `.so` 的 DT_NEEDED 在 im.elf 命名空间可解析 | 保持 20s 超时与寄存器恢复路径；先 no-op `.so`；失败时 `parse_syscall_result`/`DL_RC` 会明确报错，不写 Flash |
| im.elf 上下文 | lead 已确认服务模式 im.elf 就是装载 viewUnified2 的菜单进程；但分支插件 `VU2_MENU_ROOT_OFF/VU2_PROC_MGR_GUARD/INST` 仍为 0（`PORT-STATUS.md`）→ 注入 tab7 会崩/无效 | 本轮只验证注入链（no-op `.so`）；tab7 待 offsets 完成 |
| PID 不一致 | 155 vs 158；每次开机 PID 可能变化 | P4 环境变量 + comm 校验；探测复测 |
| macOS USB | 本机无 Sony kext、MSC 不可用、libusb 为 arm64-only；0336 claim 未实测 | 先做本机只读终端探测（B6 gate）；失败则用已证明的 Parallels/UTM Linux VM 跑 deploy（该 VM 已成功服务终端） |
| keystone 替代 | zig 汇编后端与 keystone 字节布局可能有差异（字面池/填充），但语义等价；builder 中依赖“按字节查找”的只有 bkpt 与 ELF 头（后者自建） | P5 离线验收：全部 helper 生成后 readelf/capstone 断言；先 no-op 注入 |
| `/tmp_bt` 容量 | 1 MiB 默认 + 未校验 remount | 探测第 5 项；必要时 P6 |
| Flash 安全 | `/tmp` 是 vfat Flash；任何路径放行错误都可能写 Flash | 保留 `TMPBT_PATH_RE`、tmpfs 校验、ELF 校验、31 槽位、mmap 范围、dlopen NULL 全部检查；不新增任何 `/tmp_bt` 之外的写 |

## 5. Go / No-Go

- **只读终端探测（第一步）：GO（且 Parallels Linux VM 已 PASS）**。所需能力仅 pyusb + libusb + PMCA 协议层（`pmca.usb.sony`/`generic.libusb` 在 venv 可导入），**不依赖 keystone**；若要在 macOS 本机跑，先做最小脚本：显式 `libusb_package` backend → `054c:0336` → `claim_interface(0)` → auth → `setTerminalEnable(True)` → §3 的 10 项只读命令。LEAD-terminal-result.md 已覆盖 1/2/3（部分）6（tmpfs）8；**待补**：maps 原文、libc/libdl base、remount、busybox applet、uid、version.txt、endpoint 形态。
- **纯 RAM 注入（写 `/tmp_bt` 并 ptrace/dlopen）：NO-GO（当前）**。门槛：P1+P2+P3（若 macOS 本机）/P5（keystone 替代，任何 arm64 主机都需要）+ P4（PID 155）+ 探测第 4/5/7/8/10 项通过 + 先用 no-op `.so` 验证注入链。全部满足后 GO；否则保持零 Flash 写入、仅继续只读探测。

## 6. 与 `E-terminal-probe` 的衔接（2026-11-26 21:19 更新）

同目录 `E-terminal-probe.md/.json`（`terminal-prober`）提供了一个**现成的 macOS 本机只读终端探测器** `a7r3/tools/a7r3a_terminal_probe.py`，其静态/桩测试已 PASS，可直接作为 §5 第一步的 gate 执行器。它对本审计结论的加强/修正：

1. **B3/P2 已被 E 独立复现**：E 实测本机 `usb.backend.libusb1.get_backend() == None`，且其探测器自动加载 zigvenv 的 `libusb_package/libusb-1.0.dylib`（`A7R3_LIBUSB` 可覆盖）——与本审计 P2 的方向一致；**E 证明了“只导入 `pmca.usb.sony` + `pmca.usb.driver.generic.libusb` 即可工作”**，从而 B2 的可选依赖问题在只读探测阶段可完全绕开（deploy 因还要 `getDevice/importDriver` 仍需 P1 或等价 shim）。
2. **B6/P3 的工程细节**：E 采用 `UsbBackend` 子类把 `reset()` 置空（macOS 上 reset 可能把 0336 设备踢掉）+ **50 次重试 claim interface 0（间隔 0.2 s）**。P3 建议照抄该策略，而不是一次性 claim。
3. **E 未覆盖的探测项**（本审计 §3 仍必须补）：`/proc/<pid>/maps` 原文与 libc/libdl base、**`/tmp_bt` remount 16M 测试**（B5 的决定项）、BusyBox `md5sum/chmod/mount/df`、`id`=root、`/version.txt`、`054c:0336` endpoint 形态。E 的固定命令表只含 `pidof/comm/maps/mount|grep /tmp_bt/df -k`。
4. E 的 known-good 参考（PID 155、maps 42,536 B、六库齐全、`/tmp_bt` 1 MB）与本审计采用的 `LEAD-terminal-result.md` 一致。
