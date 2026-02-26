#!/usr/bin/env python3
"""Test which buttons/axes the Xbox controller maps to on this OS."""
import pygame
import time

pygame.init()
screen = pygame.display.set_mode((200, 100))
pygame.display.set_caption("Controller Test")

j = pygame.joystick.Joystick(0)
j.init()
print(f"{j.get_name()} — {j.get_numbuttons()} buttons, {j.get_numaxes()} axes, {j.get_numhats()} hats")
print("Printing ALL raw values every second. Ctrl+C to stop.\n")

try:
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                raise KeyboardInterrupt

        axes = [round(j.get_axis(a), 2) for a in range(j.get_numaxes())]
        buttons = [j.get_button(b) for b in range(j.get_numbuttons())]
        print(f"  Axes: {axes}")
        print(f"  Btns: {buttons}")
        time.sleep(1)
except KeyboardInterrupt:
    pass

pygame.quit()
