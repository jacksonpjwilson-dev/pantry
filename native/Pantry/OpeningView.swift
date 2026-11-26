import SwiftUI
import AVFoundation
import UIKit

/// Owned by the App instance so scene activation never restarts the opening.
final class OpeningPlayback: ObservableObject {
    @Published var visible = true
    let player: AVPlayer
    private var finished: NSObjectProtocol?
    private var failed: NSObjectProtocol?
    private var watchdog: Task<Void, Never>?

    init() {
        guard let url = Bundle.main.url(forResource: "Stocked-opening", withExtension: "mp4") else {
            player = AVPlayer()
            visible = false
            return
        }
        let item = AVPlayerItem(url: url)
        player = AVPlayer(playerItem: item)
        player.isMuted = true
        finished = NotificationCenter.default.addObserver(forName: .AVPlayerItemDidPlayToEndTime, object: item, queue: .main) { [weak self] _ in self?.finish() }
        failed = NotificationCenter.default.addObserver(forName: .AVPlayerItemFailedToPlayToEndTime, object: item, queue: .main) { [weak self] _ in self?.finish() }
    }

    func start() {
        guard visible, watchdog == nil else { return }
        player.play()
        watchdog = Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 6_000_000_000)
            guard !Task.isCancelled else { return }
            self?.finish()
        }
    }

    private func finish() {
        player.pause()
        watchdog?.cancel()
        withAnimation(.easeOut(duration: 0.25)) { visible = false }
    }

    deinit {
        watchdog?.cancel()
        if let finished { NotificationCenter.default.removeObserver(finished) }
        if let failed { NotificationCenter.default.removeObserver(failed) }
    }
}

private final class OpeningPlayerView: UIView {
    override class var layerClass: AnyClass { AVPlayerLayer.self }
    var playerLayer: AVPlayerLayer { layer as! AVPlayerLayer }
}

struct OpeningVideo: UIViewRepresentable {
    let player: AVPlayer
    func makeUIView(context: Context) -> UIView {
        let view = OpeningPlayerView()
        view.backgroundColor = .clear
        view.playerLayer.videoGravity = .resizeAspect
        view.playerLayer.player = player
        return view
    }
    func updateUIView(_ uiView: UIView, context: Context) {}
}

struct OpeningView: View {
    @ObservedObject var playback: OpeningPlayback
    var body: some View {
        ZStack {
            Color(red: 0.62, green: 0.68, blue: 0.74)
            Image("LaunchArtwork").resizable().scaledToFit()
            OpeningVideo(player: playback.player)
        }
        .ignoresSafeArea()
        .accessibilityLabel("Stocked opening")
        .onAppear { playback.start() }
    }
}
