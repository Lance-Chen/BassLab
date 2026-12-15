import SwiftUI
import AppKit
import UniformTypeIdentifiers

@main
struct BassLab: App {
    var body: some Scene {
        Window("BassLab", id: "main") {
            Studio().frame(minWidth: 720, minHeight: 540)
        }
    }
}

struct Studio: View {
    @State private var input: URL?
    @State private var output: URL?
    @State private var stem = false
    @State private var auto = true
    @State private var bpm = 120
    @State private var strings = 4
    @State private var busy = false
    @State private var message = "音频在本机处理，首次分轨需下载模型。"
    @State private var scores = [Int: String]()

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            HStack {
                Label("BassLab", systemImage: "waveform").font(.title.bold())
                Spacer()
                Button("查看历次导出") {
                    NSWorkspace.shared.open(exports)
                }
                .disabled(!FileManager.default.fileExists(atPath: exports.path))
            }
            VStack(spacing: 12) {
                Image(systemName: "music.note.list").font(.largeTitle).foregroundColor(.teal)
                Text(input?.lastPathComponent ?? "把歌曲拖到这里").font(.headline)
                Button("选择音频…") {
                    let panel = NSOpenPanel()
                    panel.allowedContentTypes = [.audio]
                    if panel.runModal() == .OK, let url = panel.url { select(url) }
                }
            }
            .frame(maxWidth: .infinity).padding(20)
            .background(.teal.opacity(0.09), in: RoundedRectangle(cornerRadius: 14))
            .dropDestination(for: URL.self) { urls, _ in
                guard !busy, let url = urls.first, url.isFileURL else { return false }
                select(url)
                return true
            }
            .disabled(busy)
            HStack(spacing: 18) {
                Toggle("已是贝斯独轨", isOn: $stem)
                Toggle("自动测速", isOn: $auto)
                if !auto { Stepper("\(bpm) BPM", value: $bpm, in: 30...300) }
                Spacer()
                Button("生成两版谱", action: analyze)
                    .buttonStyle(.borderedProminent).disabled(input == nil)
            }.disabled(busy)
            HStack {
                if busy { ProgressView().controlSize(.small) }
                Text(message).foregroundColor(.secondary).lineLimit(3).textSelection(.enabled)
            }
            Divider()
            HStack {
                Picker("指法", selection: $strings) {
                    Text("四弦").tag(4)
                    Text("五弦").tag(5)
                }.pickerStyle(.segmented).frame(width: 180)
                Spacer()
                if let folder = output {
                    Button("在 Finder 中查看") { NSWorkspace.shared.open(folder) }
                    Button("打开 GP5") {
                        let file = folder.appendingPathComponent("bass\(strings).gp5")
                        if !NSWorkspace.shared.open(file) {
                            NSWorkspace.shared.activateFileViewerSelecting([file])
                        }
                    }
                }
            }
            ScrollView([.horizontal, .vertical]) {
                Text(scores[strings] ?? "生成后可在这里对照指法，节奏请查看 GP5。")
                    .font(.system(size: 15, design: .monospaced))
                    .fixedSize().textSelection(.enabled).padding()
            }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .background(.quaternary, in: RoundedRectangle(cornerRadius: 10))
        }.padding(26)
    }

    private var exports: URL {
        FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Music/BassLab")
    }

    private func select(_ url: URL) {
        input = url
        output = nil
        scores = [:]
        message = "准备就绪 · 将同时导出四弦和五弦 GP5"
    }

    private func analyze() {
        guard let file = input, !busy else { return }
        let root = Bundle.main.bundleURL.deletingLastPathComponent().deletingLastPathComponent()
        let python = root.appendingPathComponent(".venv/bin/python")
        guard FileManager.default.isExecutableFile(atPath: python.path) else {
            message = "找不到分析环境，请按 README 安装依赖并保留应用在 build 目录。"
            return
        }
        let name = String(file.deletingPathExtension().lastPathComponent.prefix(40))
        let folder = exports.appendingPathComponent(name + "-" + UUID().uuidString.prefix(8))
        let task = Process()
        task.executableURL = python
        task.currentDirectoryURL = root
        task.arguments = ["transcribe.py", file.path, "-o", folder.path]
            + (stem ? ["--stem"] : []) + (auto ? [] : ["--bpm", String(bpm)])
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
        task.environment = env
        let pipe = Pipe()
        task.standardOutput = pipe
        task.standardError = pipe
        do { try task.run() } catch {
            message = error.localizedDescription
            return
        }
        output = nil
        scores = [:]
        busy = true
        message = stem ? "正在识别音符…" : "正在分轨并识别音符，请稍候…"
        DispatchQueue.global(qos: .userInitiated).async {
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            task.waitUntilExit()
            let log = String(decoding: data, as: UTF8.self)
            DispatchQueue.main.async {
                busy = false
                guard task.terminationStatus == 0 else {
                    message = "分析失败 · " + String(log.suffix(200))
                    return
                }
                do {
                    for n in [4, 5] {
                        scores[n] = try String(contentsOf: folder.appendingPathComponent("bass\(n).txt"), encoding: .utf8)
                    }
                    output = folder
                    message = log.split(whereSeparator: { $0.isNewline }).suffix(2).joined(separator: " · ")
                } catch { message = error.localizedDescription }
            }
        }
    }
}
