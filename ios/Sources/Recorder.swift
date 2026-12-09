import AVFoundation

/// What SessionModel needs from a recorder; tests fake it.
protocol AudioRecorder {
    func start() async throws
    /// The recording, or nil if there was none. Frees the audio session for other apps.
    func stop() -> Data?
}

/// Records a spoken answer as 16 kHz mono 16-bit WAV, what the server's Whisper takes.
/// With `-cannedAudio <path>` (UI tests: the simulator may have no mic) it records nothing
/// and hands back that file instead.
final class Recorder: AudioRecorder {
    enum Failure: LocalizedError {
        case denied, failed
        var errorDescription: String? {
            switch self {
            case .denied: return "Learn can't use the microphone. Turn it on in Settings."
            case .failed: return "Recording didn't start. Try again."
            }
        }
    }

    private var recorder: AVAudioRecorder?
    private let url = FileManager.default.temporaryDirectory.appendingPathComponent("answer.wav")
    private var canned: String? { UserDefaults.standard.string(forKey: "cannedAudio") }

    func start() async throws {
        if canned != nil { return }
        guard await AVAudioApplication.requestRecordPermission() else { throw Failure.denied }
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(.record)
        try session.setActive(true)
        do {
            let r = try AVAudioRecorder(url: url, settings: [
                AVFormatIDKey: kAudioFormatLinearPCM, AVSampleRateKey: 16000, AVNumberOfChannelsKey: 1,
                AVLinearPCMBitDepthKey: 16, AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false])
            guard r.record() else { throw Failure.failed }
            recorder = r
        } catch {
            try? session.setActive(false, options: .notifyOthersOnDeactivation)  // give the audio back
            throw error
        }
    }

    func stop() -> Data? {
        if let canned { return FileManager.default.contents(atPath: canned) }
        guard let r = recorder else { return nil }
        r.stop()
        recorder = nil
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        return try? Data(contentsOf: url)
    }
}
