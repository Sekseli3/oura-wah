"""Smoothing filters for the ring's tilt."""

import math


def alpha(cutoff, dt):
    """How far one step moves towards the new sample, from 0 to 1."""
    tau = 1 / (2 * math.pi * cutoff)
    return 1 / (1 + tau / dt)


class LowPass:
    def __init__(self, cutoff):
        self.cutoff = cutoff
        self.y = None

    def __call__(self, x, dt):
        if self.y is None:
            self.y = x
        else:
            self.y += alpha(self.cutoff, dt) * (x - self.y)
        return self.y


class OneEuro:
    """Low-pass whose cutoff goes up with speed (Casiez et al. 2012)."""

    def __init__(self, min_cutoff=1.0, beta=0.05, d_cutoff=1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.y = None
        self.speed = 0.0

    def __call__(self, x, dt):
        if self.y is None:
            self.y = x
            return x
        raw_speed = (x - self.y) / dt
        self.speed += alpha(self.d_cutoff, dt) * (raw_speed - self.speed)
        cutoff = self.min_cutoff + self.beta * abs(self.speed)
        self.y += alpha(cutoff, dt) * (x - self.y)
        return self.y


class Gravity:
    """Tracks which way gravity points. Samples far from 1 g (strums, jerks) count less."""

    def __init__(self, cutoff=20.0, tolerance=700.0, floor=0.1):
        self.cutoff = cutoff
        self.tolerance = tolerance
        self.floor = floor
        self.v = None

    def trust(self, mag):
        off = (mag - 1000) / self.tolerance
        return self.floor + (1 - self.floor) * math.exp(-off * off)

    def __call__(self, x, y, z, dt):
        if self.v is None:
            self.v = [x, y, z]
            return self.v
        mag = math.sqrt(x * x + y * y + z * z)
        a = alpha(self.cutoff, dt) * self.trust(mag)
        self.v = [self.v[0] + a * (x - self.v[0]),
                  self.v[1] + a * (y - self.v[1]),
                  self.v[2] + a * (z - self.v[2])]
        return self.v


def tilt(a, b):
    """Angle in degrees from two axes of the gravity vector."""
    return math.degrees(math.atan2(a, b))
