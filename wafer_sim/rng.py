"""Seeded random numbers that give the same sequence in Python and in web/physics.js.

mulberry32 (32-bit state) for uniforms, Box-Muller for normals.
"""
from __future__ import annotations

import math


class Rng:
    def __init__(self, seed: int):
        self.s = int(seed) & 0xFFFFFFFF
        self._spare = None

    def uniform(self) -> float:
        self.s = (self.s + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.s
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

    def normal(self) -> float:
        if self._spare is not None:
            z, self._spare = self._spare, None
            return z
        u1 = max(self.uniform(), 1e-12)
        u2 = self.uniform()
        rad = math.sqrt(-2.0 * math.log(u1))
        self._spare = rad * math.sin(2.0 * math.pi * u2)
        return rad * math.cos(2.0 * math.pi * u2)
