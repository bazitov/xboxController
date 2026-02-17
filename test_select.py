#!/usr/bin/env python3
"""Test touch input for Jetpack Joyride 2 on Apple TV."""

import asyncio
import pyatv
from pyatv.const import TouchAction, InputAction
from pyatv.storage.file_storage import FileStorage


async def main():
    loop = asyncio.get_event_loop()

    # Load stored credentials from ~/.pyatv.conf (same file atvremote uses)
    storage = FileStorage.default_storage(loop)
    await storage.load()
    print("Loaded credentials from ~/.pyatv.conf")

    print("Scanning for Apple TV devices (10s)...")
    devices = await pyatv.scan(loop, timeout=10, storage=storage)

    if not devices:
        print("No Apple TV devices found on the network.")
        return

    # List all discovered devices
    print(f"\nFound {len(devices)} device(s):\n")
    for i, dev in enumerate(devices):
        print(f"  [{i}] {dev.name} ({dev.address})")
        for service in dev.services:
            cred = "YES" if service.credentials else "no"
            print(f"      - {service.protocol}, Credentials: {cred}")
        print()

    # Let the user pick a device
    if len(devices) == 1:
        choice = 0
    else:
        try:
            choice = int(input(f"Pick a device [0-{len(devices)-1}]: "))
        except (ValueError, EOFError):
            choice = 0

    config = devices[choice]
    print(f"\nConnecting to {config.name}...")
    atv = await pyatv.connect(config, loop, storage=storage)

    try:
        touch = atv.touch

        print("\n--- Test 1: Single tap (touch click) ---")
        print("  Sending single tap in 2s...")
        await asyncio.sleep(2)
        await touch.click(InputAction.SingleTap)
        print("  Sent!")

        print("\n--- Test 2: Touch press + hold 1s + release ---")
        print("  Sending in 2s...")
        await asyncio.sleep(2)
        await touch.action(500, 500, TouchAction.Press)
        print("  Press down")
        await asyncio.sleep(1)
        await touch.action(500, 500, TouchAction.Release)
        print("  Released")

        print("\n--- Test 3: Rapid tap loop (every 2s, Ctrl+C to stop) ---")
        while True:
            await asyncio.sleep(2)
            await touch.action(500, 500, TouchAction.Press)
            await asyncio.sleep(0.05)
            await touch.action(500, 500, TouchAction.Release)
            print("  -> tap")

    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        atv.close()


if __name__ == "__main__":
    asyncio.run(main())
