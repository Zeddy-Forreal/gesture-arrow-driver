import os

import numpy as np
import pygame


class Alarm:
    """Plays the alarm sound while it is switched on.
    If you put a file called alarm.wav (or alarm.mp3 / alarm.ogg) in this folder, it plays that file.
    If not, it makes a simple beep."""

    def __init__(self, folder):
        self.playing = False
        self.sound = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            for name in ("alarm.wav", "alarm.mp3", "alarm.ogg"):
                path = os.path.join(folder, name)
                if os.path.exists(path):
                    self.sound = pygame.mixer.Sound(path)
                    break
            if self.sound is None:
                self.sound = self._make_beep()
        except pygame.error as error:
            print("No sound device, the alarm will only show on screen:", error)

    def _make_beep(self):
        rate, _, channels = pygame.mixer.get_init()
        t = np.arange(int(rate * 0.4)) / rate
        beep = np.sin(2 * np.pi * 880 * t) * 0.5
        silence = np.zeros(int(rate * 0.2))
        wave = (np.concatenate([beep, silence]) * 32767).astype(np.int16)
        if channels == 2:
            wave = np.column_stack((wave, wave))
        return pygame.mixer.Sound(buffer=np.ascontiguousarray(wave).tobytes())

    def set(self, on):
        if self.sound is None:
            return
        if on and not self.playing:
            self.sound.play(loops=-1)
            self.playing = True
        elif not on and self.playing:
            self.sound.stop()
            self.playing = False
