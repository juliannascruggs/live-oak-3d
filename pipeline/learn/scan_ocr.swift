// Local Apple Vision OCR. Emit pixel boxes in the same frame as the PNG.
import Foundation
import ImageIO
import Vision

let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.usesLanguageCorrection = false
for path in CommandLine.arguments.dropFirst() {
    guard let source = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
        throw CocoaError(.fileReadCorruptFile)
    }
    try VNImageRequestHandler(cgImage: image).perform([req])
    let lines: [[String: Any]] = (req.results ?? []).compactMap { obs in
        guard let candidate = obs.topCandidates(1).first, candidate.confidence >= 0.25 else { return nil }
        let b = obs.boundingBox
        return ["text": candidate.string, "box": [Int((b.minX * CGFloat(image.width)).rounded()),
            Int(((1 - b.maxY) * CGFloat(image.height)).rounded()), Int((b.maxX * CGFloat(image.width)).rounded()),
            Int(((1 - b.minY) * CGFloat(image.height)).rounded())]]
    }
    print(String(decoding: try JSONSerialization.data(withJSONObject: lines), as: UTF8.self))
}
