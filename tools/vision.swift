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

func observations(_ image: CGImage) throws -> [VNRecognizedTextObservation] {
    let request = VNRecognizeTextRequest()
    request.revision = VNRecognizeTextRequestRevision3
    request.recognitionLevel = .accurate
    let required = ["en-US", "it-IT"]
    guard Set(required).isSubset(of: try request.supportedRecognitionLanguages())
    else { throw WorkerError.language }
    request.recognitionLanguages = required
    request.usesLanguageCorrection = false
    request.minimumTextHeight = 0.003
    do {
        try VNImageRequestHandler(cgImage: image, options: [:]).perform([request])
    } catch {
        // Vision can temporarily fail while another process initializes the model.
        // Retry recognition once within the same cancellable job and time limit.
        Thread.sleep(forTimeInterval: 0.35)
        try VNImageRequestHandler(cgImage: image, options: [:]).perform([request])
    }
    return request.results ?? []
}

// Retry only an otherwise numeric dotted quad with one unreadable group.
// Never manufacture a digit. Each of the other groups must still read identically.
func reread(_ text: String, _ image: CGImage, _ rect: CGRect, _ budget: inout Int) -> String {
    guard budget > 0, text.count <= 16, rect.width <= 512, rect.height <= 140 else { return text }
    let parts = text.split(separator: ".", omittingEmptySubsequences: false)
    func octet(_ s: Substring) -> Bool {
        (1...3).contains(s.count) && s.allSatisfy({ $0.isASCII && $0.isNumber })
    }
    guard parts.count == 4, parts.allSatisfy({ (1...3).contains($0.count) }),
          parts.filter(octet).count == 3,
          parts.contains(where: { $0.contains(where: { $0.isLetter }) }) else { return text }
    budget -= 1
    let pad = (rect.height * 0.4).rounded()
    guard let region = image.cropping(to: rect.insetBy(dx: -pad, dy: -pad)),
          let color = CGColorSpace(name: CGColorSpace.sRGB),
          let ctx = CGContext(data: nil, width: 2 * region.width, height: 2 * region.height,
                              bitsPerComponent: 8, bytesPerRow: 0, space: color,
                              bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)
    else { return text }
    ctx.interpolationQuality = .none
    ctx.draw(region, in: CGRect(x: 0, y: 0, width: ctx.width, height: ctx.height))
    guard let scaled = ctx.makeImage(), let rows = try? observations(scaled), rows.count == 1,
          let candidate = rows[0].topCandidates(1).first?.string else { return text }
    let check = candidate.split(separator: ".", omittingEmptySubsequences: false)
    guard check.count == 4, check.allSatisfy(octet),
          zip(parts, check).allSatisfy({ !octet($0.0) || $0.0 == $0.1 }) else { return text }
    return candidate
}

func recognize(_ image: CGImage) throws -> [[Word]] {
    var budget = 4

    var lines: [[Word]] = []
    for observation in try observations(image) {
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
            let frame = CGRect(x: x, y: y, width: w, height: h)
            let value = reread(String(token), image, frame, &budget)
            line.append(Word(text: value, rect: [x, y, w, h], confidence: text.confidence))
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
