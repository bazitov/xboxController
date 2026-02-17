#!/usr/bin/env python3
"""
Xbox Controller Remapping - Main Application (pyatv version)

Reads Xbox controller input via USB, remaps left joystick UP to
rapid select presses, and sends commands to Apple TV via network
using pyatv.
"""

import asyncio
import signal
import sys
import time
from typing import Optional

from config import CONFIG
from controller_input import XboxControllerInput
from frequency_mapper import FrequencyMapper
from config_editor import ConfigEditor
from appletv_control import AppleTVControl


class XboxRemapper:
    """Main application class for Xbox controller remapping."""

    def __init__(self):
        """Initialize the remapper with shared config."""
        # Shared mutable config dictionary
        self.config = CONFIG.copy()

        # Components
        self.controller: Optional[XboxControllerInput] = None
        self.atv: Optional[AppleTVControl] = None
        self.mapper: Optional[FrequencyMapper] = None
        self.config_editor: Optional[ConfigEditor] = None

        # State
        self._running = False
        self._touching = False

        # D-pad state tracking (to avoid repeat on hold)
        self._last_dpad_x = 0
        self._last_dpad_y = 0
        self._last_dpad_time = 0.0
        self._dpad_repeat_delay = 0.4  # Initial delay before repeat
        self._dpad_repeat_rate = 0.2   # Rate of repeat

        # Button state tracking (for edge detection)
        self._last_a = False
        self._last_b = False
        self._last_lb = False
        self._last_rb = False
        self._last_menu = False
        self._last_view = False

    async def setup(self) -> bool:
        """
        Initialize all components.

        Returns:
            True if setup successful, False otherwise.
        """
        print("=" * 50)
        print("Xbox Controller Remapper (Apple TV via Network)")
        print("=" * 50)

        # Initialize config editor (loads saved config from disk)
        print("\nInitializing configuration...")
        self.config_editor = ConfigEditor(self.config)
        self.config_editor.print_status()

        # Initialize frequency mapper
        self.mapper = FrequencyMapper(self.config)

        # Initialize controller input
        print("Searching for Xbox controller...")
        self.controller = XboxControllerInput()
        if not self.controller.connect():
            print("\nError: Could not connect to Xbox controller.")
            print("Make sure:")
            print("  1. Controller is connected via USB")
            print("  2. You have permission to access /dev/input devices")
            print("  3. Run: sudo usermod -aG input $USER")
            return False

        # Initialize Apple TV connection
        print("\nConnecting to Apple TV...")
        self.atv = AppleTVControl()
        if not await self.atv.connect():
            print("\nError: Could not connect to Apple TV.")
            print("Make sure:")
            print("  1. Apple TV is on the same network")
            print("  2. You've paired using: atvremote wizard")
            return False

        print("\nSetup complete!")
        return True

    async def run(self):
        """Main async event loop."""
        self._running = True

        # Start reading controller input
        self.controller.start_reading()

        print("\nRemapper running. Press Ctrl+C to stop.")
        print("-" * 50)
        print("Controls:")
        print("  Left Stick UP: Hold touch (jetpack on/off)")
        print("  D-pad:         Navigation (Up/Down/Left/Right)")
        print("  A button:      Select")
        print("  B button:      Menu/Back")
        print("  LB:            Play/Pause")
        print("  RB:            Home")
        print("  Menu button:   Home")
        print("-" * 50)

        try:
            while self._running:
                await self._process_frame()
                # Small sleep to prevent CPU spinning
                await asyncio.sleep(0.005)  # 5ms

        except asyncio.CancelledError:
            print("\n\nShutting down...")
        finally:
            self.stop()

    async def _process_frame(self):
        """Process one frame of input/output."""
        # Get current controller state
        state = self.controller.get_state()

        # Process config adjustments (right stick + X/Y buttons)
        self.config_editor.process_input(
            right_x=state['right_x'],
            right_y=state['right_y'],
            x_pressed=state['x'],
            y_pressed=state['y']
        )

        # Log controller input
        left_y = state['left_y']
        left_x = state['left_x']
        if left_y < -1000:
            print(f"  L-stick: y={left_y}")
        if state['dpad_x'] != 0 or state['dpad_y'] != 0:
            print(f"  D-pad: x={state['dpad_x']} y={state['dpad_y']}")
        for btn in ('a', 'b', 'x', 'y', 'lb', 'rb', 'menu', 'view'):
            if state[btn]:
                print(f"  Button: {btn}")

        # Left stick UP = touch hold (jetpack), release = let go
        dead_zone = self.config.get('dead_zone', 3000)
        stick_up = left_y < -dead_zone

        if stick_up and not self._touching:
            print(f"  >> TOUCH DOWN (left_y={left_y})")
            await self.atv.touch_down()
            self._touching = True
        elif not stick_up and self._touching:
            print(f"  >> TOUCH UP (left_y={left_y})")
            await self.atv.touch_up()
            self._touching = False

        # D-pad navigation (with repeat)
        now = time.time()
        await self._handle_dpad(state['dpad_x'], state['dpad_y'], now)

        # Button handling (edge detection - trigger on press)
        await self._handle_buttons(state)

    async def _handle_dpad(self, dpad_x: int, dpad_y: int, now: float):
        """Handle d-pad with initial delay and repeat."""
        # Check for state change or repeat
        state_changed = (dpad_x != self._last_dpad_x or
                        dpad_y != self._last_dpad_y)

        if state_changed:
            # State changed, send immediately
            self._last_dpad_x = dpad_x
            self._last_dpad_y = dpad_y
            self._last_dpad_time = now

            if dpad_y == -1:
                await self.atv.swipe_up()
            elif dpad_y == 1:
                await self.atv.swipe_down()

            if dpad_x == -1:
                await self.atv.swipe_left()
            elif dpad_x == 1:
                await self.atv.swipe_right()

        elif dpad_x != 0 or dpad_y != 0:
            # D-pad held, check for repeat
            time_held = now - self._last_dpad_time

            if time_held >= self._dpad_repeat_delay:
                # Calculate next repeat time
                repeats_due = int((time_held - self._dpad_repeat_delay) /
                                 self._dpad_repeat_rate)
                time_since_last_repeat = ((time_held - self._dpad_repeat_delay) %
                                         self._dpad_repeat_rate)

                if time_since_last_repeat < 0.01:  # ~10ms window
                    if dpad_y == -1:
                        await self.atv.swipe_up()
                    elif dpad_y == 1:
                        await self.atv.swipe_down()

                    if dpad_x == -1:
                        await self.atv.swipe_left()
                    elif dpad_x == 1:
                        await self.atv.swipe_right()

    async def _handle_buttons(self, state: dict):
        """Handle button presses with edge detection."""
        # A button -> Select (touch tap)
        if state['a'] and not self._last_a:
            await self.atv.select()
        self._last_a = state['a']

        # B button -> Menu/Back
        if state['b'] and not self._last_b:
            await self.atv.menu()
        self._last_b = state['b']

        # LB -> Play/Pause
        if state['lb'] and not self._last_lb:
            await self.atv.play_pause()
        self._last_lb = state['lb']

        # RB -> Home
        if state['rb'] and not self._last_rb:
            await self.atv.home()
        self._last_rb = state['rb']

        # Menu button -> Home
        if state['menu'] and not self._last_menu:
            await self.atv.home()
        self._last_menu = state['menu']

        # View button -> Menu (alternative back)
        if state['view'] and not self._last_view:
            await self.atv.menu()
        self._last_view = state['view']

    def stop(self):
        """Clean up and stop all components."""
        self._running = False

        if self.controller:
            self.controller.close()

        if self.atv:
            self.atv.close()

        print("Remapper stopped.")


async def main():
    """Main async entry point."""
    remapper = XboxRemapper()

    # Handle signals
    loop = asyncio.get_event_loop()

    def signal_handler():
        print("\nReceived shutdown signal...")
        remapper.stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, signal_handler)

    # Setup and run
    if await remapper.setup():
        await remapper.run()
    else:
        print("\nSetup failed. Exiting.")
        sys.exit(1)


if __name__ == '__main__':
    asyncio.run(main())
