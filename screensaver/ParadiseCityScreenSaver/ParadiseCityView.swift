import ScreenSaver
import SwiftUI
import Combine

// MARK: - Main Screen Saver View
@objc(ParadiseCityView)
class ParadiseCityView: ScreenSaverView {
    
    private var hostingView: NSView?
    private var viewModel = ParadiseCityViewModel()
    private var cancellables = Set<AnyCancellable>()
    
    override init?(frame: NSRect, isPreview: Bool) {
        super.init(frame: frame, isPreview: isPreview)
        setupView()
    }
    
    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setupView()
    }
    
    private func setupView() {
        // Configure animations
        animationTimeInterval = 1.0 / 30.0 // 30 FPS
        
        // Create SwiftUI hosting view
        let contentView = MissionControlView(viewModel: viewModel)
        let hostingController = NSHostingController(rootView: contentView)
        
        hostingController.view.frame = bounds
        hostingController.view.autoresizingMask = [.width, .height]
        
        addSubview(hostingController.view)
        hostingView = hostingController.view
        
        // Start data updates
        viewModel.startUpdates()
    }
    
    override func startAnimation() {
        super.startAnimation()
        viewModel.startUpdates()
    }
    
    override func stopAnimation() {
        super.stopAnimation()
        viewModel.stopUpdates()
    }
    
    override func animateOneFrame() {
        super.animateOneFrame()
        // Additional frame-based animations can go here
    }
    
    override var hasConfigureSheet: Bool {
        return true
    }
    
    override var configureSheet: NSWindow? {
        let settingsView = SettingsView(viewModel: viewModel)
        let controller = NSHostingController(rootView: settingsView)
        
        let window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 480, height: 600),
            styleMask: [.titled, .closable],
            backing: .buffered,
            defer: false
        )
        window.title = "Paradise City Mission Control Settings"
        window.contentViewController = controller
        window.center()
        
        return window
    }
}
