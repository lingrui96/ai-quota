import AppKit
import Foundation

// MARK: - Localization (Swift 5.4 compatible)

enum AppLanguage: String, CaseIterable {
    case auto = "auto"
    case en = "en"
    case zhTW = "zh-TW"
    case zhCN = "zh-CN"
    case ja = "ja"

    static func fromFlag(_ raw: String?) -> AppLanguage? {
        guard let raw = raw else {
            return nil
        }
        let cleaned = raw.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: "_", with: "-")
            .lowercased()
        if cleaned == "auto" {
            return .auto
        }
        if cleaned.hasPrefix("en") {
            return .en
        }
        if cleaned.hasPrefix("ja") {
            return .ja
        }
        if cleaned.hasPrefix("zh") {
            if cleaned.contains("hant") || cleaned.contains("tw") || cleaned.contains("hk") || cleaned.contains("mo") {
                return .zhTW
            }
            return .zhCN
        }
        return nil
    }

    func effectiveLanguage() -> AppLanguage {
        if self != .auto {
            return self
        }
        if let first = Locale.preferredLanguages.first, let detected = AppLanguage.fromFlag(first), detected != .auto {
            return detected
        }
        return .en
    }

    var menuTitle: String {
        switch self {
        case .auto:
            return "Auto"
        case .en:
            return "English"
        case .zhTW:
            return "繁體中文"
        case .zhCN:
            return "简体中文"
        case .ja:
            return "日本語"
        }
    }
}

struct L10n {
    let lang: AppLanguage

    init(_ lang: AppLanguage) {
        self.lang = lang.effectiveLanguage()
    }

    func pick(_ en: String, _ zhTW: String, _ zhCN: String, _ ja: String) -> String {
        switch lang {
        case .zhTW:
            return zhTW
        case .zhCN:
            return zhCN
        case .ja:
            return ja
        case .en, .auto:
            return en
        }
    }

    var menuHeaderTitle: String { pick("AI Subscription Quota", "AI 訂閱用量", "AI 订阅用量", "AI サブスク残量") }
    var loading: String { pick("Loading…", "載入中…", "加载中…", "読み込み中…") }
    var fetching: String { pick("Fetching subscription quotas…", "正在取得訂閱用量…", "正在获取订阅用量…", "サブスク残量を取得中…") }
    var updatedPrefix: String { pick("Updated", "更新", "更新", "更新") }
    var summaryTitle: String { pick("AI Subscription Quota", "AI 訂閱用量摘要", "AI 订阅用量摘要", "AI サブスク残量サマリー") }
    var badgeCached: String { pick("[Cached]", "[快取]", "[缓存]", "[キャッシュ]") }
    var badgeUnconfigured: String { pick("[Not Set]", "[未設定]", "[未配置]", "[未設定]") }
    var badgeError: String { pick("[Error]", "[錯誤]", "[错误]", "[エラー]") }
    var win5h: String { pick("5-Hour", "5小時", "5小时", "5時間") }
    var winWeekly: String { pick("Weekly", "一週", "一周", "週間") }
    var win24h: String { pick("24-Hour", "24小時", "24小时", "24時間") }
    var emptyNoData: String { pick("-- (No data)", "-- (無資料)", "-- (无数据)", "-- (データなし)") }
    var emptyNoWeekly: String { pick("-- (No weekly limit)", "-- (未提供週限額)", "-- (未提供周限额)", "-- (週間枠なし)") }
    var notePrefix: String { pick("Note", "註", "注", "注記") }
    var resetSoon: String { pick("Soon", "即將重置", "即将重置", "まもなく") }
    var actionRefresh: String { pick("Refresh Now", "立即刷新", "立即刷新", "今すぐ更新") }
    var actionInterval: String { pick("Refresh Interval", "自動刷新間隔", "自动刷新间隔", "自動更新間隔") }
    var actionLanguage: String { pick("Language", "語言 / Language", "语言 / Language", "言語 / Language") }
    var actionDemo: String { pick("Demo Mode", "示範模式 (Demo)", "示例模式 (Demo)", "デモモード (Demo)") }
    var actionOpenConfig: String { pick("Open Config", "開啟設定檔", "打开配置文件", "設定ファイルを開く") }
    var actionCopy: String { pick("Copy Summary", "複製純文字摘要", "复制纯文本摘要", "サマリーをコピー") }
    var actionQuit: String { pick("Quit AIQuotaBar", "結束 AIQuotaBar", "退出 AIQuotaBar", "AIQuotaBar を終了") }
    var errTimeout: String { pick("Timed out (> 25s)", "查詢逾時 (超過 25 秒)", "查询超时 (超过 25 秒)", "タイムアウト (25秒超)") }
    var errNoCLI: String { pick("ai-quota CLI not found. Run install.sh first.", "找不到 ai-quota CLI，請先執行 install.sh", "找不到 ai-quota CLI，请先运行 install.sh", "ai-quota CLI が見つかりません。install.sh を実行してください") }

    func autoOptionTitle(_ choice: AppLanguage) -> String {
        if choice == .auto {
            return pick("Auto (System)", "自動 (跟隨系統)", "自动 (跟随系统)", "自動 (システム設定)")
        }
        return choice.menuTitle
    }

    func intervalLabel(_ minutes: Int) -> String {
        switch lang {
        case .zhTW:
            return "每 \(minutes) 分鐘"
        case .zhCN:
            return "每 \(minutes) 分钟"
        case .ja:
            return "\(minutes) 分ごと"
        case .en, .auto:
            return minutes == 1 ? "Every 1 min" : "Every \(minutes) mins"
        }
    }

    func tomorrow(_ hm: String) -> String {
        switch lang {
        case .zhTW:
            return "明天 \(hm)"
        case .zhCN:
            return "明天 \(hm)"
        case .ja:
            return "明日 \(hm)"
        case .en, .auto:
            return "Tomorrow \(hm)"
        }
    }

    var weekdays: [String] {
        switch lang {
        case .zhTW:
            return ["週日", "週一", "週二", "週三", "週四", "週五", "週六"]
        case .zhCN:
            return ["周日", "周一", "周二", "周三", "周四", "周五", "周六"]
        case .ja:
            return ["日", "月", "火", "水", "木", "金", "土"]
        case .en, .auto:
            return ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        }
    }

    func formatCountdown(days: Int, hours: Int, minutes: Int) -> String {
        if days > 0 {
            switch lang {
            case .zhTW:
                return hours > 0 ? "\(days)天\(hours)小時後" : "\(days)天後"
            case .zhCN:
                return hours > 0 ? "\(days)天\(hours)小时后" : "\(days)天后"
            case .ja:
                return hours > 0 ? "\(days)日\(hours)時間後" : "\(days)日後"
            case .en, .auto:
                return hours > 0 ? "\(days)d \(hours)h" : "\(days)d"
            }
        }
        if hours > 0 {
            switch lang {
            case .zhTW:
                return minutes > 0 ? "\(hours)小時\(minutes)分後" : "\(hours)小時後"
            case .zhCN:
                return minutes > 0 ? "\(hours)小时\(minutes)分后" : "\(hours)小时后"
            case .ja:
                return minutes > 0 ? "\(hours)時間\(minutes)分後" : "\(hours)時間後"
            case .en, .auto:
                return minutes > 0 ? "\(hours)h \(minutes)m" : "\(hours)h"
            }
        }
        switch lang {
        case .zhTW:
            return "\(minutes)分後"
        case .zhCN:
            return "\(minutes)分后"
        case .ja:
            return "\(minutes)分後"
        case .en, .auto:
            return "\(minutes)m"
        }
    }

    func localizeWindowLabel(_ raw: String, windowSeconds: Int? = nil) -> String {
        let low = raw.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        if low == "5小時" || low == "5小时" || low == "5時間" || low == "5h" || low == "5-hour" || low == "5 hour" || low == "five hour" {
            return win5h
        }
        if low == "一週" || low == "一周" || low == "週間" || low == "weekly" || low == "7d" || low == "7-day" {
            return winWeekly
        }
        if low == "24小時" || low == "24小时" || low == "24時間" || low == "24h" || low == "24-hour" {
            return win24h
        }
        if raw.contains("(") && raw.hasSuffix(")"), let openIdx = raw.lastIndex(of: "(") {
            let prefix = String(raw[..<openIdx]).trimmingCharacters(in: .whitespaces)
            let startInner = raw.index(after: openIdx)
            let endInner = raw.index(before: raw.endIndex)
            let inner = String(raw[startInner..<endInner]).trimmingCharacters(in: .whitespaces)
            let locPrefix = localizeWindowLabel(prefix)
            let locInner = localizeWindowLabel(inner)
            return "\(locPrefix) (\(locInner))"
        }
        if raw.isEmpty && windowSeconds == 18000 {
            return win5h
        }
        if raw.isEmpty && windowSeconds == 604800 {
            return winWeekly
        }
        return raw
    }
}

// MARK: - Data Models (mirrors ai-quota --json)

struct QuotaWindow: Codable {
    let label: String
    let remaining_percent: Double?
    let used_percent: Double?
    let reset_at: String?
    let window_seconds: Int?
    let note: String?
}

struct ProviderQuota: Codable {
    let provider: String
    let display_name: String
    let status: String
    let fetched_at: String
    let plan: String?
    let five_hour: QuotaWindow?
    let weekly: QuotaWindow?
    let extra_windows: [QuotaWindow]
    let error: String?
    let auth_source: String?
}

struct UsageReport: Codable {
    let generated_at: String
    let environment: String
    let language: String?
    let providers: [ProviderQuota]
}

// MARK: - Formatting & Time Helpers (Swift 5.4 compatible)

func parseISODate(_ raw: String?) -> Date? {
    guard let raw = raw, !raw.isEmpty else {
        return nil
    }
    let frac = ISO8601DateFormatter()
    frac.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
    if let d = frac.date(from: raw) {
        return d
    }
    let basic = ISO8601DateFormatter()
    basic.formatOptions = [.withInternetDateTime]
    if let d = basic.date(from: raw) {
        return d
    }
    let fallback = DateFormatter()
    fallback.locale = Locale(identifier: "en_US_POSIX")
    fallback.timeZone = TimeZone(secondsFromGMT: 0)
    fallback.dateFormat = "yyyy-MM-dd'T'HH:mm:ss.SSSSSSXXXXX"
    if let d = fallback.date(from: raw) {
        return d
    }
    fallback.dateFormat = "yyyy-MM-dd'T'HH:mm:ssXXXXX"
    return fallback.date(from: raw)
}

func formatCountdown(resetAt: String?, l10n: L10n, now: Date = Date()) -> String {
    guard let target = parseISODate(resetAt) else {
        return "--"
    }
    let diff = Int(target.timeIntervalSince(now))
    if diff <= 60 {
        return l10n.resetSoon
    }
    let minutes = diff / 60
    let hours = minutes / 60
    let days = hours / 24
    return l10n.formatCountdown(days: days, hours: hours % 24, minutes: minutes % 60)
}

func formatLocalReset(resetAt: String?, l10n: L10n) -> String {
    guard let target = parseISODate(resetAt) else {
        return "--"
    }
    let cal = Calendar.current
    let hmFmt = DateFormatter()
    hmFmt.locale = Locale.current
    hmFmt.dateFormat = "HH:mm"
    let hm = hmFmt.string(from: target)

    if cal.isDateInToday(target) {
        return hm
    }
    if cal.isDateInTomorrow(target) {
        return l10n.tomorrow(hm)
    }
    let weekdays = l10n.weekdays
    let wdIdx = cal.component(.weekday, from: target) - 1
    let wdStr = (wdIdx >= 0 && wdIdx < weekdays.count) ? weekdays[wdIdx] : ""
    let mdFmt = DateFormatter()
    mdFmt.dateFormat = "MM/dd"
    return "\(wdStr) \(hm) (\(mdFmt.string(from: target)))"
}

func makeBar(remaining: Double?, width: Int = 8) -> String {
    guard let remaining = remaining else {
        return String(repeating: "░", count: width)
    }
    let clamped = max(0.0, min(100.0, remaining))
    let filled = Int((clamped / 100.0 * Double(width)).rounded())
    return String(repeating: "█", count: filled) + String(repeating: "░", count: max(0, width - filled))
}

func shortProviderCode(_ provider: String) -> String {
    switch provider {
    case "claude":
        return "C"
    case "gpt":
        return "G"
    case "gemini":
        return "Gem"
    default:
        return String(provider.prefix(1)).uppercased()
    }
}

func formatStatusBarTitle(report: UsageReport?, isLoading: Bool) -> String {
    guard let report = report else {
        return isLoading ? "AI: …" : "AI: --"
    }
    var parts: [String] = []
    for p in report.providers {
        let code = shortProviderCode(p.provider)
        let pctVal = p.five_hour?.remaining_percent ?? p.weekly?.remaining_percent
        if let pct = pctVal {
            let low5 = (p.five_hour?.remaining_percent ?? 100.0) < 20.0
            let low7 = (p.weekly?.remaining_percent ?? 100.0) < 20.0
            let warn = (low5 || low7) ? "!" : ""
            parts.append("\(code):\(Int(pct.rounded()))%\(warn)")
        } else {
            parts.append("\(code):--")
        }
    }
    let joined = parts.joined(separator: " ")
    return isLoading ? "\(joined) ↻" : joined
}

func formatWindowLine(label: String, window: QuotaWindow?, emptyHint: String, l10n: L10n, now: Date = Date()) -> String {
    let locLabel = l10n.localizeWindowLabel(label, windowSeconds: window?.window_seconds)
    guard let win = window, let rem = win.remaining_percent else {
        return "  \(locLabel): \(emptyHint)"
    }
    let bar = makeBar(remaining: rem, width: 8)
    let pct = String(format: "%5.1f%%", rem)
    if let resetAt = win.reset_at {
        let cd = formatCountdown(resetAt: resetAt, l10n: l10n, now: now)
        let local = formatLocalReset(resetAt: resetAt, l10n: l10n)
        return "  \(locLabel)  \(bar) \(pct)  (\(cd) · \(local))"
    }
    return "  \(locLabel)  \(bar) \(pct)"
}

func buildPlainTextSummary(report: UsageReport, l10n: L10n, now: Date = Date()) -> String {
    var lines: [String] = []
    lines.append("\(l10n.summaryTitle) (\(report.environment))")
    for p in report.providers {
        let planStr = p.plan != nil ? " (\(p.plan!))" : ""
        lines.append("\(p.display_name)\(planStr)")
        if let err = p.error, p.five_hour == nil && p.weekly == nil {
            lines.append("  \(err)")
        } else {
            let l5 = p.five_hour?.label ?? l10n.win5h
            let l7 = p.weekly?.label ?? l10n.winWeekly
            lines.append(formatWindowLine(label: l5, window: p.five_hour, emptyHint: "--", l10n: l10n, now: now))
            lines.append(formatWindowLine(label: l7, window: p.weekly, emptyHint: l10n.emptyNoWeekly, l10n: l10n, now: now))
        }
    }
    return lines.joined(separator: "\n")
}

// MARK: - CLI Discovery & Runner

func resolveCLIPath() -> String? {
    let fm = FileManager.default
    var candidates: [String] = []

    if let envPath = ProcessInfo.processInfo.environment["AI_QUOTA_CLI"], !envPath.isEmpty {
        candidates.append(envPath)
    }
    if let plistPath = Bundle.main.object(forInfoDictionaryKey: "AIQuotaCLIPath") as? String, !plistPath.isEmpty {
        candidates.append(plistPath)
    }

    let execURL = URL(fileURLWithPath: CommandLine.arguments[0]).resolvingSymlinksInPath()
    let execDir = execURL.deletingLastPathComponent()
    let repoBin = execDir
        .appendingPathComponent("../../../../../bin/ai-quota")
        .standardizedFileURL.path
    candidates.append(repoBin)

    let repoBinAlt = execDir
        .appendingPathComponent("../../../bin/ai-quota")
        .standardizedFileURL.path
    candidates.append(repoBinAlt)

    let homeBin = NSHomeDirectory() + "/.local/bin/ai-quota"
    candidates.append(homeBin)

    for path in candidates {
        if fm.isExecutableFile(atPath: path) {
            return path
        }
    }
    return nil
}

enum CLIFetchResult {
    case success(UsageReport)
    case failure(String)
}

func runCLI(
    cliPath: String,
    demoMode: Bool,
    forceRefresh: Bool,
    language: AppLanguage,
    completion: @escaping (CLIFetchResult) -> Void
) {
    let effLang = language.effectiveLanguage()
    let l10n = L10n(effLang)

    DispatchQueue.global(qos: .utility).async {
        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: cliPath)

        var args = ["--json", "--lang", effLang.rawValue]
        if demoMode {
            args.append("--demo")
        }
        if forceRefresh {
            args.append("--refresh")
        }
        proc.arguments = args

        var env = ProcessInfo.processInfo.environment
        let existingPath = env["PATH"] ?? "/usr/bin:/bin"
        env["PATH"] = "\(NSHomeDirectory())/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + existingPath
        proc.environment = env

        let outPipe = Pipe()
        let errPipe = Pipe()
        proc.standardOutput = outPipe
        proc.standardError = errPipe

        let lock = NSLock()
        var timedOut = false

        do {
            try proc.run()
        } catch {
            completion(.failure("Failed to launch ai-quota: \(error.localizedDescription)"))
            return
        }

        let watchdog = DispatchWorkItem {
            lock.lock()
            let running = proc.isRunning
            if running {
                timedOut = true
            }
            lock.unlock()
            if running {
                proc.terminate()
            }
        }
        DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 25.0, execute: watchdog)

        proc.waitUntilExit()
        watchdog.cancel()

        lock.lock()
        let didTimeout = timedOut
        lock.unlock()

        if didTimeout {
            completion(.failure(l10n.errTimeout))
            return
        }

        let outData = outPipe.fileHandleForReading.readDataToEndOfFile()
        let errData = errPipe.fileHandleForReading.readDataToEndOfFile()

        if proc.terminationStatus != 0 {
            let errText = String(data: errData, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            completion(.failure("ai-quota exit \(proc.terminationStatus): \(errText)"))
            return
        }

        do {
            let decoder = JSONDecoder()
            let report = try decoder.decode(UsageReport.self, from: outData)
            completion(.success(report))
        } catch {
            completion(.failure("JSON decode error: \(error.localizedDescription)"))
        }
    }
}

// MARK: - Menu Bar Controller

final class AppDelegate: NSObject, NSApplicationDelegate {
    private static let langDefaultsKey = "ai_quota_language"

    private var statusItem: NSStatusItem!
    private var refreshTimer: Timer?
    private var report: UsageReport?
    private var lastError: String?
    private var isLoading: Bool = false
    private var demoMode: Bool
    private var intervalSeconds: TimeInterval = 300
    private var selectedLanguage: AppLanguage
    private var cliPath: String?

    init(demoMode: Bool, initialLanguage: AppLanguage?) {
        self.demoMode = demoMode
        if let explicit = initialLanguage {
            self.selectedLanguage = explicit
        } else if let savedRaw = UserDefaults.standard.string(forKey: AppDelegate.langDefaultsKey),
                  let savedLang = AppLanguage(rawValue: savedRaw) {
            self.selectedLanguage = savedLang
        } else {
            self.selectedLanguage = .auto
        }
        super.init()
    }

    private var l10n: L10n {
        return L10n(selectedLanguage)
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        self.cliPath = resolveCLIPath()

        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let button = statusItem.button {
            button.font = NSFont.monospacedDigitSystemFont(ofSize: 12, weight: .medium)
            button.title = "AI: …"
        }

        rebuildMenu()
        refreshData(force: false)
        restartTimer()
    }

    private func restartTimer() {
        refreshTimer?.invalidate()
        refreshTimer = Timer.scheduledTimer(
            timeInterval: intervalSeconds,
            target: self,
            selector: #selector(handleTimerTick),
            userInfo: nil,
            repeats: true
        )
    }

    @objc private func handleTimerTick() {
        refreshData(force: false)
    }

    @objc private func handleRefreshNow() {
        refreshData(force: true)
    }

    @objc private func handleToggleDemo() {
        demoMode = !demoMode
        refreshData(force: false)
    }

    @objc private func handleSelectInterval(_ sender: NSMenuItem) {
        if let secs = sender.representedObject as? TimeInterval {
            intervalSeconds = secs
            restartTimer()
            rebuildMenu()
        }
    }

    @objc private func handleSelectLanguage(_ sender: NSMenuItem) {
        if let raw = sender.representedObject as? String, let newLang = AppLanguage(rawValue: raw) {
            selectedLanguage = newLang
            UserDefaults.standard.set(newLang.rawValue, forKey: AppDelegate.langDefaultsKey)
            rebuildMenu()
            refreshData(force: false)
        }
    }

    @objc private func handleOpenConfig() {
        guard let cli = cliPath else {
            return
        }
        let cfgPath = NSHomeDirectory() + "/.config/ai-quota/config.json"
        if !FileManager.default.fileExists(atPath: cfgPath) {
            let proc = Process()
            proc.executableURL = URL(fileURLWithPath: cli)
            proc.arguments = ["--init-config"]
            try? proc.run()
            proc.waitUntilExit()
        }
        NSWorkspace.shared.open(URL(fileURLWithPath: cfgPath))
    }

    @objc private func handleCopySummary() {
        guard let currentReport = report else {
            return
        }
        let text = buildPlainTextSummary(report: currentReport, l10n: l10n)
        let pb = NSPasteboard.general
        pb.clearContents()
        pb.setString(text, forType: .string)
    }

    @objc private func handleQuit() {
        NSApplication.shared.terminate(nil)
    }

    private func refreshData(force: Bool) {
        guard let cli = cliPath else {
            self.lastError = l10n.errNoCLI
            self.isLoading = false
            updateUI()
            return
        }
        if isLoading {
            return
        }
        isLoading = true
        updateUI()

        runCLI(cliPath: cli, demoMode: demoMode, forceRefresh: force, language: selectedLanguage) { [weak self] result in
            DispatchQueue.main.async {
                guard let strongSelf = self else {
                    return
                }
                strongSelf.isLoading = false
                switch result {
                case .success(let newReport):
                    strongSelf.report = newReport
                    strongSelf.lastError = nil
                case .failure(let message):
                    strongSelf.lastError = message
                }
                strongSelf.updateUI()
            }
        }
    }

    private func updateUI() {
        if let button = statusItem.button {
            button.title = formatStatusBarTitle(report: report, isLoading: isLoading)
        }
        rebuildMenu()
    }

    private func makeMonoMenuItem(_ title: String, color: NSColor? = nil) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: nil, keyEquivalent: "")
        var attrs: [NSAttributedString.Key: Any] = [
            .font: NSFont.monospacedSystemFont(ofSize: 12, weight: .regular)
        ]
        if let c = color {
            attrs[.foregroundColor] = c
        }
        item.attributedTitle = NSAttributedString(string: title, attributes: attrs)
        item.isEnabled = false
        return item
    }

    private func colorForRemaining(_ remaining: Double?) -> NSColor? {
        guard let rem = remaining else {
            return NSColor.secondaryLabelColor
        }
        if rem >= 50.0 {
            return NSColor.systemGreen
        }
        if rem >= 20.0 {
            return NSColor.systemOrange
        }
        return NSColor.systemRed
    }

    private func rebuildMenu() {
        let menu = NSMenu()
        let now = Date()
        let strings = l10n

        let headerTitle: String
        if let currentReport = report {
            let dt = parseISODate(currentReport.generated_at) ?? now
            let fmt = DateFormatter()
            fmt.dateFormat = "HH:mm:ss"
            let modeTag = demoMode ? " · Demo" : ""
            headerTitle = "\(strings.menuHeaderTitle) (\(currentReport.environment)\(modeTag)) · \(strings.updatedPrefix) \(fmt.string(from: dt))"
        } else {
            headerTitle = isLoading ? "\(strings.menuHeaderTitle) · \(strings.loading)" : strings.menuHeaderTitle
        }
        let headerItem = NSMenuItem(title: headerTitle, action: nil, keyEquivalent: "")
        headerItem.isEnabled = false
        menu.addItem(headerItem)

        if let err = lastError {
            menu.addItem(makeMonoMenuItem("⚠ \(err)", color: NSColor.systemRed))
        }

        menu.addItem(NSMenuItem.separator())

        if let currentReport = report {
            for (index, p) in currentReport.providers.enumerated() {
                var titleText = p.display_name
                if let plan = p.plan, !plan.isEmpty {
                    titleText += " (\(plan))"
                }
                if p.status == "cached" {
                    titleText += " \(strings.badgeCached)"
                } else if p.status == "unconfigured" {
                    titleText += " \(strings.badgeUnconfigured)"
                } else if p.status == "error" {
                    titleText += " \(strings.badgeError)"
                }
                let titleItem = NSMenuItem(title: titleText, action: nil, keyEquivalent: "")
                titleItem.attributedTitle = NSAttributedString(
                    string: titleText,
                    attributes: [
                        .font: NSFont.systemFont(ofSize: 13, weight: .semibold),
                        .foregroundColor: NSColor.labelColor
                    ]
                )
                titleItem.isEnabled = false
                menu.addItem(titleItem)

                if let err = p.error, p.five_hour == nil && p.weekly == nil {
                    let errColor = (p.status == "unconfigured") ? NSColor.secondaryLabelColor : NSColor.systemRed
                    menu.addItem(makeMonoMenuItem("  \(err)", color: errColor))
                } else {
                    let l5 = p.five_hour?.label ?? strings.win5h
                    let l7 = p.weekly?.label ?? strings.winWeekly
                    let line5 = formatWindowLine(label: l5, window: p.five_hour, emptyHint: strings.emptyNoData, l10n: strings, now: now)
                    let line7 = formatWindowLine(label: l7, window: p.weekly, emptyHint: strings.emptyNoWeekly, l10n: strings, now: now)
                    menu.addItem(makeMonoMenuItem(line5, color: colorForRemaining(p.five_hour?.remaining_percent)))
                    menu.addItem(makeMonoMenuItem(line7, color: colorForRemaining(p.weekly?.remaining_percent)))

                    for extra in p.extra_windows {
                        let extraLine = formatWindowLine(label: extra.label, window: extra, emptyHint: "--", l10n: strings, now: now)
                        menu.addItem(makeMonoMenuItem(extraLine, color: NSColor.secondaryLabelColor))
                    }
                    if let noteErr = p.error {
                        menu.addItem(makeMonoMenuItem("  \(strings.notePrefix): \(noteErr)", color: NSColor.systemOrange))
                    }
                }

                if index < currentReport.providers.count - 1 {
                    menu.addItem(NSMenuItem.separator())
                }
            }
        } else if lastError == nil {
            menu.addItem(makeMonoMenuItem(strings.fetching, color: NSColor.secondaryLabelColor))
        }

        menu.addItem(NSMenuItem.separator())

        let refreshItem = NSMenuItem(title: strings.actionRefresh, action: #selector(handleRefreshNow), keyEquivalent: "r")
        refreshItem.target = self
        menu.addItem(refreshItem)

        let intervalMenuItem = NSMenuItem(title: strings.actionInterval, action: nil, keyEquivalent: "")
        let intervalSubmenu = NSMenu()
        let intervalMinutes = [1, 3, 5, 10]
        for mins in intervalMinutes {
            let secs = TimeInterval(mins * 60)
            let optItem = NSMenuItem(title: strings.intervalLabel(mins), action: #selector(handleSelectInterval(_:)), keyEquivalent: "")
            optItem.target = self
            optItem.representedObject = secs
            optItem.state = (intervalSeconds == secs) ? .on : .off
            intervalSubmenu.addItem(optItem)
        }
        intervalMenuItem.submenu = intervalSubmenu
        menu.addItem(intervalMenuItem)

        let langMenuItem = NSMenuItem(title: strings.actionLanguage, action: nil, keyEquivalent: "")
        let langSubmenu = NSMenu()
        for choice in AppLanguage.allCases {
            let optItem = NSMenuItem(title: strings.autoOptionTitle(choice), action: #selector(handleSelectLanguage(_:)), keyEquivalent: "")
            optItem.target = self
            optItem.representedObject = choice.rawValue
            optItem.state = (selectedLanguage == choice) ? .on : .off
            langSubmenu.addItem(optItem)
        }
        langMenuItem.submenu = langSubmenu
        menu.addItem(langMenuItem)

        let demoItem = NSMenuItem(title: strings.actionDemo, action: #selector(handleToggleDemo), keyEquivalent: "")
        demoItem.target = self
        demoItem.state = demoMode ? .on : .off
        menu.addItem(demoItem)

        let cfgItem = NSMenuItem(title: strings.actionOpenConfig, action: #selector(handleOpenConfig), keyEquivalent: ",")
        cfgItem.target = self
        menu.addItem(cfgItem)

        let copyItem = NSMenuItem(title: strings.actionCopy, action: #selector(handleCopySummary), keyEquivalent: "c")
        copyItem.target = self
        copyItem.isEnabled = (report != nil)
        menu.addItem(copyItem)

        menu.addItem(NSMenuItem.separator())

        let quitItem = NSMenuItem(title: strings.actionQuit, action: #selector(handleQuit), keyEquivalent: "q")
        quitItem.target = self
        menu.addItem(quitItem)

        statusItem.menu = menu
    }
}

// MARK: - Self-Test & Entrypoint

func parseLanguageArg(_ args: [String]) -> AppLanguage? {
    for (idx, tok) in args.enumerated() {
        if tok == "--lang" || tok == "-l" {
            if idx + 1 < args.count, let parsed = AppLanguage.fromFlag(args[idx + 1]) {
                return parsed
            }
        } else if tok.hasPrefix("--lang=") {
            let val = String(tok.dropFirst("--lang=".count))
            if let parsed = AppLanguage.fromFlag(val) {
                return parsed
            }
        }
    }
    return nil
}

func runSelfTest(language: AppLanguage) -> Int32 {
    guard let cli = resolveCLIPath() else {
        fputs("SELF-TEST FAIL: ai-quota CLI not found\n", stderr)
        return 1
    }
    let sem = DispatchSemaphore(value: 0)
    var exitCode: Int32 = 1
    let l10n = L10n(language)

    runCLI(cliPath: cli, demoMode: true, forceRefresh: false, language: language) { result in
        switch result {
        case .success(let report):
            print("StatusBar: \(formatStatusBarTitle(report: report, isLoading: false))")
            print(buildPlainTextSummary(report: report, l10n: l10n))
            exitCode = 0
        case .failure(let msg):
            fputs("SELF-TEST FAIL: \(msg)\n", stderr)
            exitCode = 1
        }
        sem.signal()
    }

    _ = sem.wait(timeout: .now() + 30.0)
    return exitCode
}

let args = CommandLine.arguments
let cliLang = parseLanguageArg(args)
if args.contains("--self-test") {
    exit(runSelfTest(language: cliLang ?? .auto))
}

let demoFlag = args.contains("--demo")
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let delegate = AppDelegate(demoMode: demoFlag, initialLanguage: cliLang)
app.delegate = delegate
app.run()
