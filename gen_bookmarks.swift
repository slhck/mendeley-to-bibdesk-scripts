#!/usr/bin/env swift
// Reads lines of "relativePath\tabsolutePath" from stdin.
// For each, generates a BibDesk bdsk-file binary plist containing
// a relativePath string and macOS bookmark data.
// Outputs one base64-encoded line per input.

import Foundation

while let line = readLine() {
    let parts = line.split(separator: "\t", maxSplits: 1).map(String.init)
    guard parts.count == 2 else {
        print("MISSING")
        continue
    }

    let relativePath = parts[0]
    let absolutePath = parts[1]
    let url = URL(fileURLWithPath: absolutePath)

    guard FileManager.default.fileExists(atPath: absolutePath) else {
        print("MISSING")
        continue
    }

    do {
        let bookmarkData = try url.bookmarkData(
            options: [],
            includingResourceValuesForKeys: nil,
            relativeTo: nil
        )

        // Build a plist dict matching BibDesk's format:
        // { "relativePath": String, "bookmark": Data }
        let dict: [String: Any] = [
            "relativePath": relativePath,
            "bookmark": bookmarkData
        ]

        let plistData = try PropertyListSerialization.data(
            fromPropertyList: dict,
            format: .binary,
            options: 0
        )

        print(plistData.base64EncodedString())
    } catch {
        print("MISSING")
    }
}
