import SwiftUI
import SwiftData
import FirebaseCore
import GoogleSignIn

@main struct PantryApp: App {
    @StateObject private var store = PantryStore()
    @StateObject private var opening = OpeningPlayback()
    init() {
        FirebaseSetup.configure()
    }
    var body: some Scene {
        WindowGroup { ZStack { RootView().environmentObject(store)
                .disabled(opening.visible)
                .accessibilityHidden(opening.visible)
            if opening.visible { OpeningView(playback: opening).zIndex(1) }
        }.onOpenURL { url in
            if !GIDSignIn.sharedInstance.handle(url), url.scheme == "pantry" { store.open(url) }
        } }.modelContainer(for: LocalSnapshot.self)
    }
}
