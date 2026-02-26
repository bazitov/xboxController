"""
Apple TV Network Control via pyatv.

Provides async interface for sending remote control commands to Apple TV
over WiFi using the pyatv library.
"""

import asyncio
import json
import os
from typing import Optional

import pyatv
from pyatv.const import Protocol, TouchAction, InputAction
from pyatv.storage.file_storage import FileStorage

DEVICE_FILE = os.path.expanduser('~/.xbox-remap-device.json')
SWIPE_CONFIG = os.path.join(os.path.dirname(__file__), 'swipe_config.json')


def _swipe_params(horizontal=False):
    """Read swipe distance/duration from config file (live-reloaded)."""
    try:
        with open(SWIPE_CONFIG) as f:
            cfg = json.load(f)
        if horizontal:
            d = int(cfg.get('h_distance', cfg.get('distance', 200)))
            t = int(cfg.get('h_duration', cfg.get('duration', 150)))
        else:
            d = int(cfg.get('distance', 200))
            t = int(cfg.get('duration', 150))
        return d, t
    except Exception:
        return 200, 150


class AppleTVControl:
    """Controls Apple TV over network using pyatv."""

    def __init__(self):
        """Initialize Apple TV control."""
        self.atv: Optional[pyatv.interface.AppleTV] = None
        self.rc: Optional[pyatv.interface.RemoteControl] = None
        self.touch = None
        self._reconnect_lock = asyncio.Lock()
        self._device_id: Optional[str] = None
        self._storage: Optional[FileStorage] = None

    async def connect(self, device_id: Optional[str] = None) -> bool:
        """
        Discover and connect to Apple TV.

        Args:
            device_id: Optional device identifier to connect to specific Apple TV.
                      If None, connects to the first discovered device.

        Returns:
            True if connected successfully, False otherwise.
        """
        self._device_id = device_id

        try:
            loop = asyncio.get_event_loop()

            # Load stored credentials from ~/.pyatv.conf (saved by atvremote pair)
            self._storage = FileStorage.default_storage(loop)
            await self._storage.load()

            print("Scanning for Apple TV devices...")
            devices = await pyatv.scan(loop, timeout=5, storage=self._storage)

            if not devices:
                print("Error: No Apple TV found on the network.")
                print("Make sure:")
                print("  1. Apple TV is on the same WiFi network as this device")
                print("  2. Apple TV is powered on")
                print("  3. You've run 'atvremote wizard' to pair first")
                return False

            # Select device
            if device_id:
                device = next((d for d in devices if d.identifier == device_id), None)
                if not device:
                    print(f"Error: Device with ID '{device_id}' not found.")
                    print("Available devices:")
                    for d in devices:
                        print(f"  - {d.name} (ID: {d.identifier})")
                    return False
            else:
                # Try saved device first
                device = None
                saved_id = self._load_saved_device()
                if saved_id:
                    device = next((d for d in devices if d.identifier == saved_id), None)
                    if device:
                        print(f"Using saved device: {device.name}")
                    else:
                        print(f"Saved device not found on network, picking again...")

                if not device:
                    if len(devices) == 1:
                        device = devices[0]
                    else:
                        print(f"\nFound {len(devices)} device(s):\n")
                        for i, d in enumerate(devices):
                            print(f"  [{i}] {d.name} ({d.address})")
                        print(f"  [q] Keep saved device and exit")
                        print()
                        raw = input(f"Pick a device [0-{len(devices)-1}] or q: ").strip()
                        if raw.lower() == 'q':
                            # Re-load saved device if available
                            if saved_id:
                                device = next((d for d in devices if d.identifier == saved_id), None)
                            if not device:
                                print("No saved device to fall back on.")
                                return False
                            print(f"Keeping saved device: {device.name}")
                        else:
                            try:
                                choice = int(raw)
                            except ValueError:
                                choice = 0
                            device = devices[choice]

                    self._save_device(device.identifier, device.name)

            self._device_id = device.identifier

            print(f"Connecting to: {device.name}")
            print(f"  Available services: {[s.protocol.name for s in device.services]}")

            # Connect to the device
            self.atv = await pyatv.connect(device, loop, storage=self._storage)
            self.rc = self.atv.remote_control
            self.touch = self.atv.touch

            print(f"Connected to {device.name}!")
            print(f"  Features supported: select={self.atv.features.in_state(pyatv.const.FeatureState.Available, pyatv.const.FeatureName.Select)}")
            return True

        except Exception as e:
            print(f"Error connecting to Apple TV: {e}")
            return False

    async def reconnect(self) -> bool:
        """
        Attempt to reconnect to Apple TV.

        Returns:
            True if reconnected successfully, False otherwise.
        """
        async with self._reconnect_lock:
            if self.atv:
                self.close()

            print("Attempting to reconnect to Apple TV...")
            # Don't pass device_id — use saved device file instead
            # (device IDs can change between scans)
            return await self.connect()

    async def _ensure_connected(self) -> bool:
        """Ensure we're connected, reconnect if needed."""
        if self.rc is None:
            return await self.reconnect()
        return True

    async def touch_down(self):
        """Send touch press (hold jetpack)."""
        if await self._ensure_connected():
            try:
                await self.touch.action(500, 500, TouchAction.Press)
            except Exception as e:
                print(f"Error sending touch_down: {e}")

    async def touch_up(self):
        """Send touch release (release jetpack)."""
        if await self._ensure_connected():
            try:
                await self.touch.action(500, 500, TouchAction.Release)
            except Exception as e:
                print(f"Error sending touch_up: {e}")

    async def select(self):
        """Send select via touch tap (works in-game)."""
        if await self._ensure_connected():
            try:
                await self.touch.click(InputAction.SingleTap)
            except Exception as e:
                print(f"Error sending select: {e}")
                await self.reconnect()

    async def menu(self):
        """Send menu/back command (like B button)."""
        if await self._ensure_connected():
            try:
                await self.rc.menu()
            except Exception as e:
                print(f"Error sending menu: {e}")
                await self.reconnect()

    async def up(self):
        """Send up navigation (one item)."""
        if await self._ensure_connected():
            try:
                await self.rc.up()
            except Exception as e:
                print(f"Error sending up: {e}")
                await self.reconnect()

    async def down(self):
        """Send down navigation (one item)."""
        if await self._ensure_connected():
            try:
                await self.rc.down()
            except Exception as e:
                print(f"Error sending down: {e}")
                await self.reconnect()

    async def left(self):
        """Send left navigation (one item)."""
        if await self._ensure_connected():
            try:
                await self.rc.left()
            except Exception as e:
                print(f"Error sending left: {e}")
                await self.reconnect()

    async def right(self):
        """Send right navigation (one item)."""
        if await self._ensure_connected():
            try:
                await self.rc.right()
            except Exception as e:
                print(f"Error sending right: {e}")
                await self.reconnect()

    async def swipe_up(self):
        """Send swipe up."""
        if await self._ensure_connected():
            try:
                d, t = _swipe_params()
                h = d // 2
                await self.touch.swipe(500, 500 + h, 500, 500 - h, t)
            except Exception as e:
                print(f"Error sending swipe_up: {e}")
                await self.reconnect()

    async def swipe_down(self):
        """Send swipe down."""
        if await self._ensure_connected():
            try:
                d, t = _swipe_params()
                h = d // 2
                await self.touch.swipe(500, 500 - h, 500, 500 + h, t)
            except Exception as e:
                print(f"Error sending swipe_down: {e}")
                await self.reconnect()

    async def swipe_left(self):
        """Send swipe left."""
        if await self._ensure_connected():
            try:
                d, t = _swipe_params(horizontal=True)
                h = d // 2
                await self.touch.swipe(500 + h, 500, 500 - h, 500, t)
            except Exception as e:
                print(f"Error sending swipe_left: {e}")
                await self.reconnect()

    async def swipe_right(self):
        """Send swipe right."""
        if await self._ensure_connected():
            try:
                d, t = _swipe_params(horizontal=True)
                h = d // 2
                await self.touch.swipe(500 - h, 500, 500 + h, 500, t)
            except Exception as e:
                print(f"Error sending swipe_right: {e}")
                await self.reconnect()

    async def play_pause(self):
        """Send play/pause command."""
        if await self._ensure_connected():
            try:
                await self.rc.play_pause()
            except Exception as e:
                print(f"Error sending play_pause: {e}")
                await self.reconnect()

    async def play(self):
        """Send play command."""
        if await self._ensure_connected():
            try:
                await self.rc.play()
            except Exception as e:
                print(f"Error sending play: {e}")
                await self.reconnect()

    async def pause(self):
        """Send pause command."""
        if await self._ensure_connected():
            try:
                await self.rc.pause()
            except Exception as e:
                print(f"Error sending pause: {e}")
                await self.reconnect()

    async def home(self):
        """Send home command (return to home screen)."""
        if await self._ensure_connected():
            try:
                await self.rc.home()
            except Exception as e:
                print(f"Error sending home: {e}")
                await self.reconnect()

    @staticmethod
    def _load_saved_device() -> Optional[str]:
        """Load saved device identifier from disk."""
        if os.path.exists(DEVICE_FILE):
            try:
                with open(DEVICE_FILE, 'r') as f:
                    return json.load(f).get('identifier')
            except (json.JSONDecodeError, IOError):
                pass
        return None

    @staticmethod
    def _save_device(identifier: str, name: str):
        """Save chosen device to disk."""
        try:
            with open(DEVICE_FILE, 'w') as f:
                json.dump({'identifier': identifier, 'name': name}, f)
            print(f"Saved device choice: {name}")
        except IOError as e:
            print(f"Warning: Could not save device choice: {e}")

    def is_connected(self) -> bool:
        """Check if connected to Apple TV."""
        return self.atv is not None and self.rc is not None

    def close(self):
        """Close the connection to Apple TV."""
        if self.atv:
            self.atv.close()
            self.atv = None
            self.rc = None
            self.touch = None
            print("Disconnected from Apple TV.")
