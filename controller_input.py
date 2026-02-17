"""
Xbox Controller Input Reader using evdev.

Reads input events from an Xbox controller connected via USB
and provides thread-safe access to controller state.
"""

import threading
from typing import Optional, Callable
import evdev
from evdev import ecodes


class XboxControllerInput:
    """Reads and tracks Xbox controller state via evdev."""

    # Xbox controller event codes
    ABS_LEFT_X = ecodes.ABS_X
    ABS_LEFT_Y = ecodes.ABS_Y
    ABS_RIGHT_X = ecodes.ABS_RX
    ABS_RIGHT_Y = ecodes.ABS_RY
    ABS_LEFT_TRIGGER = ecodes.ABS_Z
    ABS_RIGHT_TRIGGER = ecodes.ABS_RZ
    ABS_DPAD_X = ecodes.ABS_HAT0X
    ABS_DPAD_Y = ecodes.ABS_HAT0Y

    # Button codes for Xbox controller
    BTN_A = ecodes.BTN_SOUTH
    BTN_B = ecodes.BTN_EAST
    BTN_X = ecodes.BTN_WEST
    BTN_Y = ecodes.BTN_NORTH
    BTN_LB = ecodes.BTN_TL
    BTN_RB = ecodes.BTN_TR
    BTN_VIEW = ecodes.BTN_SELECT
    BTN_MENU = ecodes.BTN_START
    BTN_LSTICK = ecodes.BTN_THUMBL
    BTN_RSTICK = ecodes.BTN_THUMBR
    BTN_XBOX = ecodes.BTN_MODE

    def __init__(self, device_path: Optional[str] = None):
        """
        Initialize controller input reader.

        Args:
            device_path: Path to input device (e.g., /dev/input/event0).
                        If None, auto-detects Xbox controller.
        """
        self.device: Optional[evdev.InputDevice] = None
        self.device_path = device_path
        self._lock = threading.Lock()
        self._running = False
        self._read_thread: Optional[threading.Thread] = None

        # Controller state
        self._state = {
            # Analog sticks (range: -32768 to 32767)
            'left_x': 0,
            'left_y': 0,
            'right_x': 0,
            'right_y': 0,
            # Triggers (range: 0 to 1023, normalize to 0-255 for HID)
            'left_trigger': 0,
            'right_trigger': 0,
            # D-pad
            'dpad_x': 0,  # -1 left, 0 center, 1 right
            'dpad_y': 0,  # -1 up, 0 center, 1 down
            # Buttons (boolean)
            'a': False,
            'b': False,
            'x': False,
            'y': False,
            'lb': False,
            'rb': False,
            'view': False,
            'menu': False,
            'lstick': False,
            'rstick': False,
            'xbox': False,
        }

        # Callbacks for state changes
        self._callbacks: list[Callable] = []

    def find_xbox_controller(self) -> Optional[str]:
        """
        Auto-detect Xbox controller device path.

        Returns:
            Device path string or None if not found.
        """
        devices = [evdev.InputDevice(path) for path in evdev.list_devices()]

        for device in devices:
            name_lower = device.name.lower()
            if 'xbox' in name_lower or 'microsoft' in name_lower:
                # Verify it has the expected capabilities
                caps = device.capabilities()
                if ecodes.EV_ABS in caps and ecodes.EV_KEY in caps:
                    print(f"Found Xbox controller: {device.name} at {device.path}")
                    return device.path

        # Also check for generic game controllers that might be Xbox
        for device in devices:
            caps = device.capabilities()
            if ecodes.EV_ABS in caps and ecodes.EV_KEY in caps:
                abs_caps = caps.get(ecodes.EV_ABS, [])
                # Check for gamepad-like capabilities (dual sticks + triggers)
                abs_codes = [c[0] if isinstance(c, tuple) else c for c in abs_caps]
                if (ecodes.ABS_X in abs_codes and ecodes.ABS_Y in abs_codes and
                    ecodes.ABS_RX in abs_codes and ecodes.ABS_RY in abs_codes):
                    print(f"Found gamepad: {device.name} at {device.path}")
                    return device.path

        return None

    def connect(self) -> bool:
        """
        Connect to the Xbox controller.

        Returns:
            True if connected successfully, False otherwise.
        """
        if self.device_path is None:
            self.device_path = self.find_xbox_controller()

        if self.device_path is None:
            print("Error: No Xbox controller found")
            return False

        try:
            self.device = evdev.InputDevice(self.device_path)
            print(f"Connected to: {self.device.name}")
            print(f"Device path: {self.device_path}")
            return True
        except (FileNotFoundError, PermissionError) as e:
            print(f"Error connecting to controller: {e}")
            return False

    def start_reading(self):
        """Start background thread to read controller events."""
        if self._running:
            return

        if self.device is None:
            if not self.connect():
                return

        self._running = True
        self._read_thread = threading.Thread(target=self._read_loop, daemon=True)
        self._read_thread.start()

    def stop_reading(self):
        """Stop the reading thread."""
        self._running = False
        if self._read_thread:
            self._read_thread.join(timeout=1.0)

    def _read_loop(self):
        """Main loop for reading controller events."""
        try:
            for event in self.device.read_loop():
                if not self._running:
                    break

                self._process_event(event)
        except OSError as e:
            print(f"Controller disconnected: {e}")
            self._running = False

    def _process_event(self, event):
        """Process a single input event and update state."""
        with self._lock:
            if event.type == ecodes.EV_ABS:
                self._process_abs_event(event)
            elif event.type == ecodes.EV_KEY:
                self._process_key_event(event)

        # Notify callbacks
        for callback in self._callbacks:
            callback(self._state.copy())

    def _process_abs_event(self, event):
        """Process analog input events."""
        if event.code == self.ABS_LEFT_X:
            self._state['left_x'] = event.value
        elif event.code == self.ABS_LEFT_Y:
            self._state['left_y'] = event.value
        elif event.code == self.ABS_RIGHT_X:
            self._state['right_x'] = event.value
        elif event.code == self.ABS_RIGHT_Y:
            self._state['right_y'] = event.value
        elif event.code == self.ABS_LEFT_TRIGGER:
            # Normalize from 0-1023 to 0-255
            self._state['left_trigger'] = event.value * 255 // 1023
        elif event.code == self.ABS_RIGHT_TRIGGER:
            self._state['right_trigger'] = event.value * 255 // 1023
        elif event.code == self.ABS_DPAD_X:
            self._state['dpad_x'] = event.value
        elif event.code == self.ABS_DPAD_Y:
            self._state['dpad_y'] = event.value

    def _process_key_event(self, event):
        """Process button events."""
        pressed = event.value == 1

        if event.code == self.BTN_A:
            self._state['a'] = pressed
        elif event.code == self.BTN_B:
            self._state['b'] = pressed
        elif event.code == self.BTN_X:
            self._state['x'] = pressed
        elif event.code == self.BTN_Y:
            self._state['y'] = pressed
        elif event.code == self.BTN_LB:
            self._state['lb'] = pressed
        elif event.code == self.BTN_RB:
            self._state['rb'] = pressed
        elif event.code == self.BTN_VIEW:
            self._state['view'] = pressed
        elif event.code == self.BTN_MENU:
            self._state['menu'] = pressed
        elif event.code == self.BTN_LSTICK:
            self._state['lstick'] = pressed
        elif event.code == self.BTN_RSTICK:
            self._state['rstick'] = pressed
        elif event.code == self.BTN_XBOX:
            self._state['xbox'] = pressed

    def add_callback(self, callback: Callable):
        """Add a callback function to be called on state changes."""
        self._callbacks.append(callback)

    def remove_callback(self, callback: Callable):
        """Remove a callback function."""
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    def get_state(self) -> dict:
        """Get a copy of the current controller state."""
        with self._lock:
            return self._state.copy()

    def get_left_stick_y(self) -> int:
        """Get left stick Y axis value (-32768 to 32767)."""
        with self._lock:
            return self._state['left_y']

    def get_left_stick_x(self) -> int:
        """Get left stick X axis value (-32768 to 32767)."""
        with self._lock:
            return self._state['left_x']

    def get_right_stick_x(self) -> int:
        """Get right stick X axis value (-32768 to 32767)."""
        with self._lock:
            return self._state['right_x']

    def get_right_stick_y(self) -> int:
        """Get right stick Y axis value (-32768 to 32767)."""
        with self._lock:
            return self._state['right_y']

    def get_button(self, button_name: str) -> bool:
        """
        Get button state by name.

        Args:
            button_name: One of 'a', 'b', 'x', 'y', 'lb', 'rb',
                        'view', 'menu', 'lstick', 'rstick', 'xbox'
        """
        with self._lock:
            return self._state.get(button_name.lower(), False)

    def close(self):
        """Close the controller connection."""
        self.stop_reading()
        if self.device:
            self.device.close()
            self.device = None
