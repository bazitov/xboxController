"""
Real-Time Configuration Editor.

Allows adjusting frequency and timing settings using the physical
Xbox controller's right stick and X/Y buttons.
"""

import json
import os
import time


CONFIG_FILE = os.path.expanduser('~/.xbox-remap-config.json')


class ConfigEditor:
    """Handles real-time configuration adjustments via controller input."""

    def __init__(self, config: dict):
        """
        Initialize the config editor.

        Args:
            config: Shared mutable configuration dictionary.
        """
        self.config = config
        self.last_update = 0.0
        self.update_interval = config.get('config_update_interval', 0.1)
        self.xy_hold_start = None  # Track X+Y combo hold time
        self._last_saved_config = None

        # Load saved config from disk
        self.load_from_disk()

    def load_from_disk(self):
        """Load saved configuration from disk if it exists."""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    saved = json.load(f)
                    # Update only the adjustable keys
                    for key in ['up_min_freq', 'up_max_freq', 'button_hold_ms']:
                        if key in saved:
                            self.config[key] = saved[key]
                    self._last_saved_config = saved.copy()
                    print(f"Loaded config from disk: min={saved.get('up_min_freq')}Hz, "
                          f"max={saved.get('up_max_freq')}Hz, "
                          f"hold={saved.get('button_hold_ms')}ms")
            except (json.JSONDecodeError, IOError) as e:
                print(f"Warning: Could not load config file: {e}")
                self._last_saved_config = self._get_saveable_config()
        else:
            self._last_saved_config = self._get_saveable_config()

    def _get_saveable_config(self) -> dict:
        """Get the subset of config that should be saved to disk."""
        return {
            'up_min_freq': self.config['up_min_freq'],
            'up_max_freq': self.config['up_max_freq'],
            'button_hold_ms': self.config['button_hold_ms'],
        }

    def save_to_disk(self):
        """Persist current configuration to disk."""
        to_save = self._get_saveable_config()
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(to_save, f, indent=2)
            self._last_saved_config = to_save.copy()
        except IOError as e:
            print(f"Warning: Could not save config file: {e}")

    def reset_to_last_saved(self):
        """Reset configuration to last saved values from disk."""
        if self._last_saved_config:
            for key, value in self._last_saved_config.items():
                self.config[key] = value
            print(f"Reset to saved config: min={self.config['up_min_freq']}Hz, "
                  f"max={self.config['up_max_freq']}Hz, "
                  f"hold={self.config['button_hold_ms']}ms")
        else:
            # Reload from disk if no cached version
            self.load_from_disk()

    def process_input(self, right_x: int, right_y: int,
                      x_pressed: bool, y_pressed: bool) -> bool:
        """
        Process controller input for configuration adjustment.

        Args:
            right_x: Right stick X axis (-32768 to 32767)
            right_y: Right stick Y axis (-32768 to 32767)
            x_pressed: True if X button is currently pressed
            y_pressed: True if Y button is currently pressed

        Returns:
            True if config was changed, False otherwise
        """
        now = time.time()

        # X+Y combo: hold for 2 seconds to reset to last saved config
        if x_pressed and y_pressed:
            if self.xy_hold_start is None:
                self.xy_hold_start = now
            elif now - self.xy_hold_start >= 2.0:
                print("X+Y held for 2 seconds - resetting to last saved config...")
                self.reset_to_last_saved()
                self.xy_hold_start = None  # Reset timer
                return True
            # Don't process other inputs while X+Y are held
            return False
        else:
            self.xy_hold_start = None

        # Rate limit updates
        if now - self.last_update < self.update_interval:
            return False

        changed = False
        stick_threshold = 15000  # Threshold for stick movement

        # Get limits from config
        freq_min_limit = self.config.get('freq_min_limit', 1)
        freq_max_limit = self.config.get('freq_max_limit', 50)
        hold_min_limit = self.config.get('hold_min_limit', 10)
        hold_max_limit = self.config.get('hold_max_limit', 200)

        # Right stick Y-axis: adjust up_max_freq
        if right_y < -stick_threshold:  # UP
            new_val = min(freq_max_limit, self.config['up_max_freq'] + 1)
            if new_val != self.config['up_max_freq']:
                self.config['up_max_freq'] = new_val
                changed = True
        elif right_y > stick_threshold:  # DOWN
            # Ensure max_freq stays above min_freq
            new_val = max(self.config['up_min_freq'] + 1,
                         self.config['up_max_freq'] - 1)
            if new_val != self.config['up_max_freq']:
                self.config['up_max_freq'] = new_val
                changed = True

        # Right stick X-axis: adjust up_min_freq
        if right_x > stick_threshold:  # RIGHT
            # Ensure min_freq stays below max_freq
            new_val = min(self.config['up_max_freq'] - 1,
                         self.config['up_min_freq'] + 1)
            if new_val != self.config['up_min_freq']:
                self.config['up_min_freq'] = new_val
                changed = True
        elif right_x < -stick_threshold:  # LEFT
            new_val = max(freq_min_limit, self.config['up_min_freq'] - 1)
            if new_val != self.config['up_min_freq']:
                self.config['up_min_freq'] = new_val
                changed = True

        # X button (alone): decrease button_hold_ms
        if x_pressed and not y_pressed:
            new_val = max(hold_min_limit, self.config['button_hold_ms'] - 5)
            if new_val != self.config['button_hold_ms']:
                self.config['button_hold_ms'] = new_val
                changed = True

        # Y button (alone): increase button_hold_ms
        if y_pressed and not x_pressed:
            new_val = min(hold_max_limit, self.config['button_hold_ms'] + 5)
            if new_val != self.config['button_hold_ms']:
                self.config['button_hold_ms'] = new_val
                changed = True

        if changed:
            self.last_update = now
            self.save_to_disk()
            print(f"Config updated: min={self.config['up_min_freq']}Hz, "
                  f"max={self.config['up_max_freq']}Hz, "
                  f"hold={self.config['button_hold_ms']}ms")

        return changed

    def get_current_config(self) -> dict:
        """Get current adjustable config values."""
        return {
            'up_min_freq': self.config['up_min_freq'],
            'up_max_freq': self.config['up_max_freq'],
            'button_hold_ms': self.config['button_hold_ms'],
        }

    def print_status(self):
        """Print current configuration status."""
        print("\n=== Current Configuration ===")
        print(f"  Min Frequency: {self.config['up_min_freq']} Hz")
        print(f"  Max Frequency: {self.config['up_max_freq']} Hz")
        print(f"  Button Hold:   {self.config['button_hold_ms']} ms")
        print(f"  Dead Zone:     {self.config.get('dead_zone', 3000)}")
        print("\n=== Controls ===")
        print("  Right Stick UP/DOWN:   Adjust max frequency")
        print("  Right Stick LEFT/RIGHT: Adjust min frequency")
        print("  Y Button:              Increase button hold time")
        print("  X Button:              Decrease button hold time")
        print("  X+Y (hold 2s):         Reset to last saved config")
        print("==============================\n")
