"""
Frequency Mapper for Joystick-to-Button conversion.

Maps joystick Y-axis position to A button press frequency.
Only the UP direction triggers button presses.
"""


class FrequencyMapper:
    """Maps joystick position to button press frequency."""

    def __init__(self, config: dict):
        """
        Initialize the frequency mapper.

        Args:
            config: Configuration dictionary (shared, mutable).
                   Must contain 'up_min_freq', 'up_max_freq', 'dead_zone'.
        """
        self.config = config

    def map_joystick_to_frequency(self, y_value: int) -> float:
        """
        Convert joystick Y-axis position to button press frequency.

        Args:
            y_value: Y-axis value from -32768 (full up) to +32767 (full down)

        Returns:
            Frequency in Hz (0 = no button presses)

        Note:
            Only UP direction (negative values) triggers A button presses.
            DOWN direction returns 0 (no remapping, passes through normally).
        """
        dead_zone = self.config.get('dead_zone', 3000)
        up_min_freq = self.config.get('up_min_freq', 5)
        up_max_freq = self.config.get('up_max_freq', 20)

        # Joystick DOWN or in dead zone = no A button presses
        if y_value >= -dead_zone:
            return 0.0

        # Joystick UP: Map -32768 to -dead_zone -> max_freq to min_freq
        # Further up (more negative) = faster presses
        # Normalize: how far past dead zone (0 to 1)
        max_range = 32768 - dead_zone
        distance_from_dead_zone = abs(y_value) - dead_zone
        normalized = min(1.0, distance_from_dead_zone / max_range)

        # Map to frequency range
        # At the edge of dead zone (normalized=0): min_freq
        # At full up (normalized=1): max_freq
        frequency = up_min_freq + (normalized * (up_max_freq - up_min_freq))

        return frequency

    def calculate_interval(self, frequency: float) -> float:
        """
        Calculate the time interval between button presses.

        Args:
            frequency: Button press frequency in Hz

        Returns:
            Interval in seconds (0 if frequency is 0)
        """
        if frequency <= 0:
            return 0.0
        return 1.0 / frequency

    def should_inject_button(self, y_value: int) -> bool:
        """
        Check if we should inject A button presses.

        Args:
            y_value: Left stick Y-axis value

        Returns:
            True if joystick is pushed UP past dead zone
        """
        dead_zone = self.config.get('dead_zone', 3000)
        return y_value < -dead_zone

    def get_debug_info(self, y_value: int) -> dict:
        """
        Get debug information for current joystick position.

        Args:
            y_value: Left stick Y-axis value

        Returns:
            Dictionary with mapping details
        """
        frequency = self.map_joystick_to_frequency(y_value)
        interval = self.calculate_interval(frequency)
        dead_zone = self.config.get('dead_zone', 3000)

        return {
            'y_value': y_value,
            'dead_zone': dead_zone,
            'in_dead_zone': abs(y_value) < dead_zone,
            'direction': 'up' if y_value < 0 else ('down' if y_value > 0 else 'center'),
            'injecting': self.should_inject_button(y_value),
            'frequency_hz': round(frequency, 2),
            'interval_ms': round(interval * 1000, 2) if interval > 0 else 0,
            'min_freq': self.config.get('up_min_freq', 5),
            'max_freq': self.config.get('up_max_freq', 20),
        }
