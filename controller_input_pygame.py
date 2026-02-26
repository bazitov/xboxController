"""
Xbox Controller Input Reader using pygame.

Cross-platform (macOS/Windows/Linux) alternative to the evdev-based reader.
Provides the same interface as XboxControllerInput.

On macOS, pygame events must be pumped on the main thread, so polling
happens inline in get_state() instead of a background thread.
"""

from typing import Optional, Callable
import pygame


class XboxControllerInput:
    """Reads and tracks Xbox controller state via pygame."""

    def __init__(self, device_index: int = 0):
        self._device_index = device_index
        self._joystick: Optional[pygame.joystick.JoystickType] = None

        # Controller state (same format as evdev version)
        self._state = {
            'left_x': 0,
            'left_y': 0,
            'right_x': 0,
            'right_y': 0,
            'left_trigger': 0,
            'right_trigger': 0,
            'dpad_x': 0,
            'dpad_y': 0,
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

        self._callbacks: list[Callable] = []

    def connect(self) -> bool:
        pygame.init()
        pygame.display.set_mode((1, 1))
        pygame.joystick.init()

        count = pygame.joystick.get_count()
        if count == 0:
            print("Error: No controllers found")
            return False

        if count > 1:
            print(f"Found {count} controllers:")
            for i in range(count):
                j = pygame.joystick.Joystick(i)
                j.init()
                print(f"  [{i}] {j.get_name()}")

        self._joystick = pygame.joystick.Joystick(self._device_index)
        self._joystick.init()
        print(f"Connected to: {self._joystick.get_name()}")
        return True

    def start_reading(self):
        """No-op on macOS — polling happens in get_state()."""
        pass

    def stop_reading(self):
        pass

    def _poll_state(self):
        j = self._joystick
        if j is None:
            return

        # Pump events on main thread
        pygame.event.pump()

        # Sticks: pygame gives -1.0 to 1.0, scale to -32768..32767
        self._state['left_x'] = int(j.get_axis(0) * 32767)
        self._state['left_y'] = int(j.get_axis(1) * 32767)
        self._state['right_x'] = int(j.get_axis(2) * 32767)
        self._state['right_y'] = int(j.get_axis(3) * 32767)

        # Triggers: axis 4/5, range -1.0 to 1.0, map to 0-255
        if j.get_numaxes() > 4:
            self._state['left_trigger'] = int((j.get_axis(4) + 1) * 127.5)
        if j.get_numaxes() > 5:
            self._state['right_trigger'] = int((j.get_axis(5) + 1) * 127.5)

        # Buttons (Xbox layout: A=0, B=1, X=2, Y=3, LB=4, RB=5,
        #          View=6, Menu=7, LStick=8, RStick=9, Xbox=10)
        nb = j.get_numbuttons()
        self._state['a'] = j.get_button(0) if nb > 0 else False
        self._state['b'] = j.get_button(1) if nb > 1 else False
        self._state['x'] = j.get_button(2) if nb > 2 else False
        self._state['y'] = j.get_button(3) if nb > 3 else False
        self._state['lb'] = j.get_button(4) if nb > 4 else False
        self._state['rb'] = j.get_button(5) if nb > 5 else False
        self._state['view'] = j.get_button(6) if nb > 6 else False
        self._state['menu'] = j.get_button(7) if nb > 7 else False
        self._state['lstick'] = j.get_button(8) if nb > 8 else False
        self._state['rstick'] = j.get_button(9) if nb > 9 else False
        self._state['xbox'] = j.get_button(10) if nb > 10 else False

        # D-pad (hat 0)
        if j.get_numhats() > 0:
            hat = j.get_hat(0)
            self._state['dpad_x'] = hat[0]
            self._state['dpad_y'] = -hat[1]  # pygame hat Y is inverted

    def get_state(self) -> dict:
        self._poll_state()
        return self._state.copy()

    def add_callback(self, callback: Callable):
        self._callbacks.append(callback)

    def remove_callback(self, callback: Callable):
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    def close(self):
        if self._joystick:
            self._joystick.quit()
            self._joystick = None
        pygame.quit()
