import SwiftUI
import AppKit
import Foundation

@main
struct A7R3AInjectorApp: App {
    @StateObject private var model = AppModel()
    var body: some Scene {
        WindowGroup {
            ContentView(model: model)
                .frame(minWidth: 760, minHeight: 560)
        }
        .windowResizability(.contentMinSize)
    }
}

final class AppModel: ObservableObject {
    @Published var connected = false
    @Published var mode = "未检测"
    @Published var busy = false
    @Published var status = "等待检测"
    @Published var autoInject = true
    @Published var vmHost = "10.211.55.5"
    @Published var vmPort = "9999"
    @Published var logs = ""
    private let py: URL
    private let helper: URL
    private let zigLib: URL
    private var didAutoInject = false
    private var pollBlockedUntil = Date.distantPast

    init() {
        let res = Bundle.main.resourceURL!
        py = res.appendingPathComponent("python/bin/python3.12")
        helper = res.appendingPathComponent("app/app_inject.py")
        zigLib = res.appendingPathComponent("app/ziglib")
        poll()
    }

    private func append(_ s: String) {
        let ts = DateFormatter.localizedString(from: Date(), dateStyle: .none, timeStyle: .medium)
        logs += "[\(ts)] \(s)\n"
        if logs.count > 200_000 { logs = String(logs.suffix(150_000)) }
    }

    func refresh() { run(["--detect", "--recover", "--host", vmHost, "--port", vmPort]) }
    func poll() {
        if !busy && Date() >= pollBlockedUntil {
            run(["--detect", "--host", vmHost, "--port", vmPort], quiet: true)
        }
    }
    func inject() { run(["--inject", "--recover", "--host", vmHost, "--port", vmPort]) }
    func quitModule() { run(["--quit", "--recover", "--host", vmHost, "--port", vmPort]) }

    private func run(_ args: [String], quiet: Bool = false) {
        guard !busy else { return }
        busy = true
        if !quiet {
            if args.contains("--inject") {
                status = "正在注入拓展菜单…"
            } else if args.contains("--quit") {
                status = "正在卸载模块…"
            } else if args.contains("--recover") {
                status = "正在检测 VM（必要时自动恢复，通常 5–20 秒）…"
            } else {
                status = "正在检测相机…"
            }
            append("运行: \(args.joined(separator: " "))")
        }
        DispatchQueue.global(qos: .userInitiated).async {
            let p = Process()
            p.executableURL = self.py
            p.arguments = [self.helper.path] + args
            var env = ProcessInfo.processInfo.environment
            let appDir = self.helper.deletingLastPathComponent().path
            env["PYTHONPATH"] = appDir + ":" + appDir + "/vendor"
            env["ZIG_LIB_DIR"] = self.zigLib.path
            env["A7R3_ASM_BACKEND"] = "zig"
            env["A7R3_ZIG"] = appDir + "/zig"
            env["A7R3_PMCA_DIR"] = appDir
            p.environment = env
            let pipe = Pipe()
            p.standardOutput = pipe
            p.standardError = pipe
            var out = ""
            do {
                try p.run()
                let data = pipe.fileHandleForReading.readDataToEndOfFile()
                p.waitUntilExit()
                out = String(data: data, encoding: .utf8) ?? ""
            } catch {
                out = "启动 Python 失败: \(error.localizedDescription)"
            }
            DispatchQueue.main.async {
                self.consume(out, code: p.terminationStatus)
            }
        }
    }

    private func consume(_ text: String, code: Int32) {
        var other: [String] = []
        for raw in text.split(separator: "\n", omittingEmptySubsequences: false) {
            let line = String(raw)
            if line.hasPrefix("EVENT:") {
                let json = String(line.dropFirst(6))
                if let d = json.data(using: .utf8),
                   let obj = try? JSONSerialization.jsonObject(with: d) as? [String: Any] {
                    let type = obj["type"] as? String ?? ""
                    switch type {
                    case "detect":
                        connected = obj["connected"] as? Bool ?? false
                        mode = obj["mode"] as? String ?? "未知"
                        if connected {
                            // Keep the 3 s poll away while the scheduled
                            // auto-inject (+0.6 s) runs, or it can grab busy
                            // and silently drop the injection.
                            pollBlockedUntil = Date().addingTimeInterval(10)
                            let pid = obj["pid"] as? String ?? "?"
                            status = "已连接 VM bridge，im.elf PID = \(pid)"
                            if autoInject && !didAutoInject {
                                didAutoInject = true
                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) { self.inject() }
                            }
                        } else {
                            status = "未连接 VM bridge"
                            didAutoInject = false
                            pollBlockedUntil = Date().addingTimeInterval(15)
                        }
                    case "vm":
                        connected = obj["connected"] as? Bool ?? false
                        if connected { status = "已连接 VM bridge" }
                    case "status":
                        status = obj["message"] as? String ?? status
                    case "log":
                        append(obj["message"] as? String ?? "")
                    case "inject":
                        status = "注入完成"
                    case "error":
                        let kind = obj["kind"] as? String ?? "operation"
                        if kind == "connect" {
                            connected = false
                            didAutoInject = false
                            pollBlockedUntil = Date().addingTimeInterval(15)
                            status = "错误：连接失败（点「检测 VM」自动恢复）"
                        } else {
                            // Firmware/deploy/uninstall failure: connection is
                            // still alive; do not trigger the auto-inject loop.
                            status = "错误：操作失败（见日志；可手动重试）"
                        }
                        append("ERROR: " + (obj["message"] as? String ?? ""))
                        if let t = obj["trace"] as? String { append(t) }
                    default: break
                    }
                }
            } else if !line.trimmingCharacters(in: .whitespaces).isEmpty {
                other.append(line)
            }
        }
        if !other.isEmpty { append(other.joined(separator: "\n")) }
        busy = false
        if connected && status == "注入完成" { status = "拓展菜单已注入：MENU → 第7类 → 拓展菜单" }
    }
}

struct ContentView: View {
    @ObservedObject var model: AppModel

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 12) {
                ZStack {
                    Circle().fill(model.connected ? Color.green : Color.gray.opacity(0.4))
                        .frame(width: 14, height: 14)
                    if model.busy {
                        ProgressView().controlSize(.small).scaleEffect(0.7)
                    }
                }
                VStack(alignment: .leading, spacing: 2) {
                    Text("A7R3A 拓展菜单注入器").font(.system(size: 22, weight: .semibold))
                    Text("ILCE-7RM3A · V1.80 全功能拓展菜单 · 屏幕校色").font(.caption).foregroundStyle(.secondary)
                }
                Spacer()
                Text(model.connected ? model.mode : "未连接")
                    .font(.system(.caption, design: .monospaced))
                    .padding(.horizontal, 8).padding(.vertical, 4)
                    .background(model.connected ? Color.green.opacity(0.15) : Color.gray.opacity(0.15))
                    .clipShape(Capsule())
            }

            GroupBox {
                VStack(alignment: .leading, spacing: 8) {
                    Text(model.status).font(.headline)
                    Text("1. 在 Linux VM（Parallels/UTM）中接上相机，运行 VM-Bridge/r3a_rpc_bridge.py\n2. App 会依次：加载 fl4 内核模块 → 上传双显载荷 → 注入完整拓展菜单\n3. 填 VM 地址，点「检测 VM」→「一键注入拓展菜单」\n4. 注入后：MENU → 第7类 → 拓展菜单（第1/2/3页）；重启相机后需重新注入\n5. LUT / BULB14 / STAPLE 依赖 fl4；LUT 打开「SD 卡 LUT 包」会自动扫描（也可手动刷新）\n6. v2.4：「检测 VM / 注入」遇到相机句柄失效时，会自动尝试 Parallels USB 重连并重启 VM bridge；失败会给出原始错误。")
                        .font(.caption).foregroundStyle(.secondary)
                }.frame(maxWidth: .infinity, alignment: .leading)
            }

            HStack {
                Text("VM 地址").font(.caption)
                TextField("10.211.55.5", text: $model.vmHost).frame(width: 150)
                    .textFieldStyle(.roundedBorder)
                Text("端口").font(.caption)
                TextField("9999", text: $model.vmPort).frame(width: 70)
                    .textFieldStyle(.roundedBorder)
                Spacer()
            }
            Toggle("检测到 VM 相机后自动注入", isOn: $model.autoInject)
                .toggleStyle(.switch)

            HStack(spacing: 10) {
                Button("检测 VM") { model.refresh() }
                Button("一键注入拓展菜单") { model.inject() }
                    .buttonStyle(.borderedProminent)
                Button("卸载模块") { model.quitModule() }
                Spacer()
                if model.busy { ProgressView().controlSize(.small) }
            }.disabled(model.busy)

            HStack {
                Text("日志").font(.headline)
                Spacer()
                Button("清空") { model.logs = "" }.buttonStyle(.link)
            }
            ScrollView {
                Text(model.logs.isEmpty ? "（暂无日志）" : model.logs)
                    .font(.system(size: 11, design: .monospaced))
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(8)
            }
            .background(Color(nsColor: .textBackgroundColor))
            .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.gray.opacity(0.25)))
            .clipShape(RoundedRectangle(cornerRadius: 8))
        }
        .padding(20)
        .onReceive(Timer.publish(every: 3, on: .main, in: .common).autoconnect()) { _ in
            model.poll()
        }
    }
}
