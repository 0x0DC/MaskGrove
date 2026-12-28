// Developer-only AppKit probe. Query only the visible synthetic test window.
import AppKit

private func attribute(_ object: NSObject, _ name: String) -> AnyObject? {
    let selector = NSSelectorFromString(name)
    guard object.responds(to: selector) else { return nil }
    return object.perform(selector)?.takeUnretainedValue()
}

private func descendants(_ object: NSObject, depth: Int = 0) -> [NSObject] {
    if depth > 16 { return [] }
    let items = attribute(object, "accessibilityChildren") as? [NSObject] ?? []
    return [object] + items.flatMap { descendants($0, depth: depth + 1) }
}

// Return flags only. No UI strings leave this process.
@_cdecl("maskgrove_accessibility")
public func inspect(_ english: Int32) -> Int32 {
    let lang = english == 1 ? 1 : 0
    let titles = ["Scegli un esempio", "Choose a sample"]
    let picker = NSApp.windows.first(where: { titles.contains($0.title) && $0.isVisible })
    if let picker, picker.title != titles[lang] { return -1 }
    let main = NSApp.windows.first(where: { $0.title == "MaskGrove" && $0.isVisible })
    guard let window = picker ?? main else { return -1 }
    let items = descendants(window)
    let labels = items.flatMap { item in
        ["accessibilityTitle", "accessibilityLabel", "accessibilityValue",
         "accessibilityHelp"].compactMap { attribute(item, $0) as? String }
    }.joined(separator: "|")
    var flags: Int32 = 0
    func localized(_ it: String, _ en: String) -> [String] { [lang == 0 ? it : en] }
    for (index, alternatives) in [
        localized("Prova un esempio", "Try a sample"),
        localized("Esporta PNG", "Export PNG"),
        ["marta@example.com"],
        ["10.1.2.3", "192.0.2.42"],
        localized("Ho controllato l’anteprima", "I checked the preview"),
        ["Email"],
        localized("Ticket chiaro", "Light ticket"),
        localized("Ticket scuro", "Dark ticket"),
        localized("IP o versione?", "IP or version?"),
        localized("English", "Italiano")
    ].enumerated() {
        if alternatives.contains(where: { labels.contains($0) }) {
            flags |= 1 << index
        }
    }
    return flags
}
