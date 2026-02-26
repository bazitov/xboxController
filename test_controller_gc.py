#!/usr/bin/env python3
"""Test the GCController-based controller input."""
import time
from controller_input_gc import XboxControllerInput

ctrl = XboxControllerInput()
if not ctrl.connect():
    exit(1)

ctrl.start_reading()
print("Reading controller state. Ctrl+C to stop.\n")

try:
    while True:
        state = ctrl.get_state()
        lx, ly = state['left_x'], state['left_y']
        rx, ry = state['right_x'], state['right_y']
        lt, rt = state['left_trigger'], state['right_trigger']
        dx, dy = state['dpad_x'], state['dpad_y']
        btns = ''.join(
            k[0].upper() for k in ['a', 'b', 'x', 'y', 'lb', 'rb', 'menu', 'view']
            if state[k]
        )
        print(
            f"  L({lx:+6d},{ly:+6d}) R({rx:+6d},{ry:+6d})"
            f"  LT={lt:3d} RT={rt:3d}"
            f"  D({dx:+d},{dy:+d})"
            f"  [{btns}]"
        )
        time.sleep(0.1)
except KeyboardInterrupt:
    print("\nDone.")
finally:
    ctrl.close()
