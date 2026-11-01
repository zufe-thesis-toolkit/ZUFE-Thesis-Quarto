import CoreText
import Foundation

// CTeX's macOS font set uses these Apple downloadable fonts. On a headless
// runner, implicit downloads can wait indefinitely for FontRegistryUI.
// Prepare them through Apple's asynchronous API before starting XeLaTeX:
// https://developer.apple.com/documentation/technologyoverviews/fonts
let names = [
    "STKaitiSC-Regular", "STKaitiSC-Bold", "STFangsong",
    "PingFangSC-Regular", "STBaoliSC-Regular",
    "STYuanti-SC-Light", "STYuanti-SC-Regular", "STYuanti-SC-Bold",
]
let arguments = Array(CommandLine.arguments.dropFirst())
guard arguments == ["--check"] || arguments == ["--download"] else {
    fputs("Usage: swift scripts/prepare-macos-fonts.swift --check|--download\n", stderr)
    exit(2)
}

// Bound the whole process, including any unexpected synchronous Core Text call.
DispatchQueue.global().asyncAfter(deadline: .now() + 120) {
    fputs("macOS font preparation exceeded 120 seconds.\n", stderr)
    exit(124)
}

if arguments == ["--download"] {
    let descriptors = names.map {
        CTFontDescriptorCreateWithAttributes([kCTFontNameAttribute: $0] as CFDictionary)
    }
    let finished = DispatchSemaphore(value: 0)
    var failed = false
    let started = CTFontDescriptorMatchFontDescriptorsWithProgressHandler(
        descriptors as CFArray, nil
    ) { state, progress in
        switch state {
        case .willBeginDownloading:
            fputs("Downloading Apple document fonts...\n", stderr)
        case .didFailWithError:
            failed = true
            fputs("Font download failed: \(progress)\n", stderr)
        case .didFinish:
            finished.signal()
        default:
            break
        }
        return true
    }
    guard started else {
        fputs("Core Text could not start font preparation.\n", stderr)
        exit(1)
    }
    finished.wait()
    guard !failed else { exit(1) }
}

// Inspect installed font files without matching a missing name, which could
// invoke the same implicit download that stalled XeLaTeX.
let collection = CTFontCollectionCreateFromAvailableFonts(nil)
let installed = CTFontCollectionCreateMatchingFontDescriptors(collection) as? [CTFontDescriptor] ?? []
var available = Set<String>()
for descriptor in installed {
    if let name = CTFontDescriptorCopyAttribute(descriptor, kCTFontNameAttribute) as? String,
       let url = CTFontDescriptorCopyAttribute(descriptor, kCTFontURLAttribute) as? URL,
       FileManager.default.fileExists(atPath: url.path) {
        available.insert(name)
    }
}
let missing = names.filter { !available.contains($0) }
guard missing.isEmpty else {
    fputs("Missing installed macOS fonts: \(missing.joined(separator: ", "))\n", stderr)
    exit(1)
}
print("macOS document fonts ready: \(names.joined(separator: ", "))")
