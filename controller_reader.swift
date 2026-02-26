/// Reads Xbox controller via GCController and streams JSON state to stdout.
/// Requires a visible window (macOS GCController requirement).
import Cocoa
import GameController

setbuf(stdout, nil)

class AppDelegate: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    var label: NSTextField!
    var controller: GCController?

    func applicationDidFinishLaunching(_ notification: Notification) {
        // Visible focused window required for GCController input on macOS
        window = NSWindow(
            contentRect: NSRect(x: 20, y: 20, width: 260, height: 40),
            styleMask: [.titled],
            backing: .buffered,
            defer: false
        )
        window.title = "Xbox Controller"
        window.isReleasedWhenClosed = false
        window.level = .floating  // stay on top
        // Position top-left of screen
        if let screen = NSScreen.main {
            let sx = screen.visibleFrame.origin.x
            let sy = screen.visibleFrame.origin.y + screen.visibleFrame.height - 40
            window.setFrameOrigin(NSPoint(x: sx, y: sy))
        }
        label = NSTextField(labelWithString: "Waiting for controller...")
        label.frame = NSRect(x: 8, y: 8, width: 244, height: 24)
        label.font = NSFont.monospacedSystemFont(ofSize: 11, weight: .regular)
        window.contentView?.addSubview(label)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)

        NotificationCenter.default.addObserver(
            forName: .GCControllerDidConnect, object: nil, queue: .main
        ) { [weak self] note in
            if let c = note.object as? GCController, self?.controller == nil {
                self?.controller = c
                self?.label.stringValue = "Connected: \(c.vendorName ?? "Controller")"
                self?.emit(event: "connected", name: c.vendorName ?? "Controller")
            }
        }
        NotificationCenter.default.addObserver(
            forName: .GCControllerDidDisconnect, object: nil, queue: .main
        ) { [weak self] note in
            if let c = note.object as? GCController, c === self?.controller {
                self?.controller = nil
                self?.label.stringValue = "Disconnected"
                self?.emit(event: "disconnected", name: c.vendorName ?? "Controller")
            }
        }

        GCController.startWirelessControllerDiscovery {}

        if let c = GCController.controllers().first {
            controller = c
            label.stringValue = "Connected: \(c.vendorName ?? "Controller")"
            emit(event: "connected", name: c.vendorName ?? "Controller")
        }

        // Poll at ~50 Hz and emit state
        Timer.scheduledTimer(withTimeInterval: 0.02, repeats: true) { [weak self] _ in
            self?.pollAndEmit()
        }

        // Read stdin for quit signal (parent closes pipe → we exit)
        DispatchQueue.global().async {
            while let _ = readLine() {}
            exit(0)
        }
    }

    func emit(event: String, name: String) {
        let json = "{\"event\":\"\(event)\",\"name\":\"\(name)\"}"
        print(json)
    }

    func pollAndEmit() {
        guard let gp = controller?.extendedGamepad else { return }
        let lx = gp.leftThumbstick.xAxis.value
        let ly = gp.leftThumbstick.yAxis.value
        let rx = gp.rightThumbstick.xAxis.value
        let ry = gp.rightThumbstick.yAxis.value
        let lt = gp.leftTrigger.value
        let rt = gp.rightTrigger.value
        let a = gp.buttonA.isPressed
        let b = gp.buttonB.isPressed
        let x = gp.buttonX.isPressed
        let y = gp.buttonY.isPressed
        let lb = gp.leftShoulder.isPressed
        let rb = gp.rightShoulder.isPressed
        let ls = gp.leftThumbstickButton?.isPressed ?? false
        let rs = gp.rightThumbstickButton?.isPressed ?? false
        let menu = gp.buttonMenu.isPressed
        let opts = gp.buttonOptions?.isPressed ?? false
        let home = gp.buttonHome?.isPressed ?? false
        let du = gp.dpad.up.isPressed
        let dd = gp.dpad.down.isPressed
        let dl = gp.dpad.left.isPressed
        let dr = gp.dpad.right.isPressed

        // Compact JSON — one line per poll
        let json = String(format:
            "{\"lx\":%.4f,\"ly\":%.4f,\"rx\":%.4f,\"ry\":%.4f," +
            "\"lt\":%.4f,\"rt\":%.4f," +
            "\"a\":%d,\"b\":%d,\"x\":%d,\"y\":%d," +
            "\"lb\":%d,\"rb\":%d,\"ls\":%d,\"rs\":%d," +
            "\"menu\":%d,\"view\":%d,\"xbox\":%d," +
            "\"du\":%d,\"dd\":%d,\"dl\":%d,\"dr\":%d}",
            lx, ly, rx, ry, lt, rt,
            a ? 1 : 0, b ? 1 : 0, x ? 1 : 0, y ? 1 : 0,
            lb ? 1 : 0, rb ? 1 : 0, ls ? 1 : 0, rs ? 1 : 0,
            menu ? 1 : 0, opts ? 1 : 0, home ? 1 : 0,
            du ? 1 : 0, dd ? 1 : 0, dl ? 1 : 0, dr ? 1 : 0)
        print(json)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
