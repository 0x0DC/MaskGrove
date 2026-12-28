// Local OCR worker. Input is two little-endian UInt32 dimensions, then RGBX pixels.
// Output is a JSON array of lines. All coordinates use the oriented image's top left.
import CoreGraphics
import Foundation
import Vision

struct Word: Encodable {
    let text: String
    let rect: [Int]
    let confidence: Float
}

enum WorkerError: Error { case input, language, geometry }

func parseImage(_ data: Data) throws -> CGImage {
    guard data.count >= 8 else { throw WorkerError.input }
    let width = Int(data.withUnsafeBytes { $0.loadUnaligned(as: UInt32.self) }.littleEndian)
    let height = Int(data.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: 4, as: UInt32.self) }.littleEndian)
    guard width > 0, height > 0, width <= 32768, height <= 32768,
          width * height <= 40000000, data.count == 8 + width * height * 4,
          let pixels = CGDataProvider(data: data.dropFirst(8) as CFData),
          let space = CGColorSpace(name: CGColorSpace.sRGB),
          let image = CGImage(
            width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 32,
            bytesPerRow: width * 4, space: space,
            bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue),
            provider: pixels, decode: nil, shouldInterpolate: false, intent: .defaultIntent
          ) else { throw WorkerError.input }
    return image
}

func recognize(_ image: CGImage) throws -> [[Word]] {
    let request = VNRecognizeTextRequest()
    request.revision = VNRecognizeTextRequestRevision3
    request.recognitionLevel = .accurate
    let required = ["en-US", "it-IT"]
    guard Set(required).isSubset(of: try request.supportedRecognitionLanguages())
    else { throw WorkerError.language }
    request.recognitionLanguages = required
    request.usesLanguageCorrection = false
    request.minimumTextHeight = 0.003
    try VNImageRequestHandler(cgImage: image, options: [:]).perform([request])

    var lines: [[Word]] = []
    for observation in request.results ?? [] {
        guard let text = observation.topCandidates(1).first else { continue }
        let string = text.string
        var line: [Word] = []
        for token in string.split(whereSeparator: { $0.isWhitespace }) {
            guard let box = try text.boundingBox(for: token.startIndex..<token.endIndex)
            else { throw WorkerError.geometry }
            let bounds = VNImageRectForNormalizedRect(box.boundingBox, image.width, image.height)
            let x = max(0, Int(floor(bounds.minX)))
            let y = max(0, image.height - Int(ceil(bounds.maxY)))
            let w = min(image.width, Int(ceil(bounds.maxX))) - x
            let h = min(image.height, image.height - Int(floor(bounds.minY))) - y
            guard w > 0, h > 0 else { throw WorkerError.geometry }
            line.append(Word(text: String(token), rect: [x, y, w, h], confidence: text.confidence))
        }
        if !line.isEmpty { lines.append(line) }
    }
    return lines
}

do {
    let input = try FileHandle.standardInput.readToEnd() ?? Data()
    let lines = try recognize(parseImage(input))
    try FileHandle.standardOutput.write(contentsOf: JSONEncoder().encode(lines))
} catch {
    // Diagnostic output can include recognized text. Report only failure to the parent.
    exit(1)
}
