import AVFoundation

/// What SessionModel needs from a recorder; tests fake it.
protocol AudioRecorder: AnyObject {
  func start() async throws
  /// The recording, or nil if there was none. Frees the audio session for other apps.
  func stop() -> Data?
  /// The last recording again: it stays in the temporary files until `discard` or the next one.
  func kept() -> Data?
  func discard()
  /// Called when a call, another app or a broken audio system stops the recording.
  var onCut: (() -> Void)? { get set }
  /// How loud the mic is right now, 0 to 1.
  var level: Double { get }
}

extension AudioRecorder {
  var level: Double { 0 }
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
  var onCut: (() -> Void)?
  private var observers: [NSObjectProtocol] = []

  deinit { stopWatching() }

  private func watch() {
    stopWatching()
    let center = NotificationCenter.default
    observers = [
      center.addObserver(
        forName: AVAudioSession.interruptionNotification, object: nil, queue: .main
      ) { [weak self] in
        let type = $0.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt
        if type == AVAudioSession.InterruptionType.began.rawValue { self?.onCut?() }
      },
      center.addObserver(
        forName: AVAudioSession.mediaServicesWereResetNotification, object: nil, queue: .main
      ) { [weak self] _ in self?.onCut?() },
    ]
  }

  private func stopWatching() {
    observers.forEach(NotificationCenter.default.removeObserver)
    observers = []
  }

  func start() async throws {
    if canned != nil { return watch() }
    guard await AVAudioApplication.requestRecordPermission() else { throw Failure.denied }
    let session = AVAudioSession.sharedInstance()
    try session.setCategory(.record)
    try session.setActive(true)
    do {
      let r = try AVAudioRecorder(
        url: url,
        settings: [
          AVFormatIDKey: kAudioFormatLinearPCM, AVSampleRateKey: 16000, AVNumberOfChannelsKey: 1,
          AVLinearPCMBitDepthKey: 16, AVLinearPCMIsFloatKey: false,
          AVLinearPCMIsBigEndianKey: false,
        ])
      r.isMeteringEnabled = true
      guard r.record() else { throw Failure.failed }
      recorder = r
      watch()
    } catch {
      try? session.setActive(false, options: .notifyOthersOnDeactivation)  // give the audio back
      throw error
    }
  }

  func stop() -> Data? {
    stopWatching()
    if canned != nil { return kept() }
    guard let r = recorder else { return nil }
    r.stop()
    recorder = nil
    try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    return kept()
  }

  func kept() -> Data? { FileManager.default.contents(atPath: canned ?? url.path) }

  func discard() { try? FileManager.default.removeItem(at: url) }

  var level: Double {
    if canned != nil { return 0.6 }
    guard let r = recorder else { return 0 }
    r.updateMeters()
    return Self.share(ofPower: r.averagePower(forChannel: 0))
  }

  /// Decibels as the meter shows them: a quiet room sits near -50, close speech near -10.
  static func share(ofPower db: Float) -> Double { min(max((Double(db) + 50) / 40, 0), 1) }
}
