"""
Xbox Controller Input via macOS Game Controller framework.

Spawns a Swift helper (controller_reader) that streams JSON state to stdout.
Provides the same interface as the evdev and pygame versions.
"""

import fcntl
import json
import os
import subprocess
from typing import Optional, Callable


class XboxControllerInput:
    """Reads Xbox controller state via the controller_reader Swift helper."""

    def __init__(self, device_index: int = 0):
        self._device_index = device_index
        self._process: Optional[subprocess.Popen] = None
        self._buf = ''  # leftover bytes from partial reads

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
        self._connected = False

    def connect(self) -> bool:
        helper = os.path.join(os.path.dirname(__file__), 'controller_reader')
        if not os.path.isfile(helper):
            print(f"Error: controller_reader not found at {helper}")
            print("Build it with: swiftc -framework Cocoa -framework GameController -O -o controller_reader controller_reader.swift")
            return False

        self._process = subprocess.Popen(
            [helper],
            stdout=subprocess.PIPE,
            stdin=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

        # Wait for the "connected" event (up to 5 seconds)
        import time
        deadline = time.time() + 5
        while time.time() < deadline:
            raw = self._process.stdout.readline()
            if not raw:
                continue
            line = raw.decode('utf-8', errors='replace').strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if msg.get('event') == 'connected':
                print(f"Connected to: {msg.get('name', 'Controller')}")
                self._connected = True
                # Set stdout to non-blocking so get_state() can drain buffer
                fd = self._process.stdout.fileno()
                flags = fcntl.fcntl(fd, fcntl.F_GETFL)
                fcntl.fcntl(fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)
                return True

        print("Error: No controller detected by helper")
        self._process.terminate()
        self._process = None
        return False

    def start_reading(self):
        """No-op — reading happens inline in get_state()."""
        pass

    def _drain_and_update(self):
        """Read all available data from the pipe, parse the latest line."""
        try:
            chunk = self._process.stdout.read(65536)
            if chunk:
                self._buf += chunk.decode('utf-8', errors='replace')
        except (BlockingIOError, OSError):
            pass

        if '\n' not in self._buf:
            return

        # Split into lines, keep any partial trailing data
        lines = self._buf.split('\n')
        self._buf = lines[-1]  # keep incomplete trailing line
        complete_lines = lines[:-1]

        # Find the last state line (skip event messages)
        for line in reversed(complete_lines):
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if 'event' in data:
                continue
            # Found latest state — update and stop
            self._state['left_x'] = int(data.get('lx', 0) * 32767)
            self._state['left_y'] = int(-data.get('ly', 0) * 32767)
            self._state['right_x'] = int(data.get('rx', 0) * 32767)
            self._state['right_y'] = int(-data.get('ry', 0) * 32767)
            self._state['left_trigger'] = int(data.get('lt', 0) * 255)
            self._state['right_trigger'] = int(data.get('rt', 0) * 255)
            dl = data.get('dl', 0)
            dr = data.get('dr', 0)
            du = data.get('du', 0)
            dd = data.get('dd', 0)
            self._state['dpad_x'] = dr - dl
            self._state['dpad_y'] = dd - du
            self._state['a'] = bool(data.get('a', 0))
            self._state['b'] = bool(data.get('b', 0))
            self._state['x'] = bool(data.get('x', 0))
            self._state['y'] = bool(data.get('y', 0))
            self._state['lb'] = bool(data.get('lb', 0))
            self._state['rb'] = bool(data.get('rb', 0))
            self._state['view'] = bool(data.get('view', 0))
            self._state['menu'] = bool(data.get('menu', 0))
            self._state['lstick'] = bool(data.get('ls', 0))
            self._state['rstick'] = bool(data.get('rs', 0))
            self._state['xbox'] = bool(data.get('xbox', 0))
            break

    def stop_reading(self):
        pass

    def get_state(self) -> dict:
        self._drain_and_update()
        return self._state.copy()

    def add_callback(self, callback: Callable):
        self._callbacks.append(callback)

    def remove_callback(self, callback: Callable):
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    def close(self):
        if self._process:
            self._process.terminate()
            self._process.wait(timeout=3)
            self._process = None
        self._connected = False
