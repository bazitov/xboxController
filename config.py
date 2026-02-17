"""
Configuration settings for Xbox Controller Remapping.

These are the default values that can be adjusted in real-time
using the right joystick and X/Y buttons on the physical controller.
"""

CONFIG = {
    # Frequency settings (adjustable in real-time via right stick)
    'up_min_freq': 5,                           # Minimum frequency when pushing up (Hz)
    'up_max_freq': 20,                          # Maximum frequency at full up (Hz)
    'button_hold_ms': 50,                       # Not used for pyatv (instant commands)

    # Limits for real-time adjustment
    'freq_min_limit': 1,                        # Lowest allowed min_freq
    'freq_max_limit': 50,                       # Highest allowed max_freq
    'hold_min_limit': 10,                       # Shortest button hold (ms) - legacy
    'hold_max_limit': 200,                      # Longest button hold (ms) - legacy

    # Fixed settings
    'dead_zone': 3000,                          # Joystick dead zone threshold
    'config_update_interval': 0.1,              # Seconds between config changes
}
