"""Geometry and online kinematic triggering for Mott & Wobbrock's Bubble Lens.

Reference: 2014-BubbleLens.pdf, pp. 3-5. No timing measurements are recorded.
"""

from collections import deque
from math import exp, hypot


class KinematicTrigger:
    """Resample at 100 Hz and detect the second peak after Gaussian smoothing.

    A symmetric, 13-sample Gaussian (sigma=3 samples) delays detection by
    approximately 60 ms. The first peak is ballistic; the second is corrective.
    """

    PERIOD = .01
    _WEIGHTS = tuple(exp(-i*i / 18.) for i in range(-6, 7))

    def __init__(self):
        self.samples = deque([0.] * 13, maxlen=13)
        self.elapsed = self.integral = self.previous = 0.
        self.rising = False
        self.peaks = 0
        self.ready = False

    def update(self, speed, duration):
        if duration <= 0 or self.ready:
            return
        while duration > 1e-12:
            step = min(duration, self.PERIOD - self.elapsed)
            self.integral += max(0., speed) * step
            self.elapsed += step
            duration -= step
            if self.elapsed < self.PERIOD - 1e-12:
                continue
            self.samples.append(self.integral / self.PERIOD)
            value = sum(w*v for w, v in zip(self._WEIGHTS, self.samples))
            value /= sum(self._WEIGHTS)
            delta = value - self.previous
            if delta > 1e-6:
                self.rising = True
            elif delta < -1e-6 and self.rising:
                self.peaks += 1
                self.rising = False
                self.ready = self.peaks >= 2
            self.previous = value
            self.elapsed = self.integral = 0.


def circle(target):
    """Normalize the existing (radius, x[, y]) representation."""
    return target[0], target[1], target[2] if len(target) > 2 else 0.


def edge_distance(a, b):
    ra, xa, ya = circle(a)
    rb, xb, yb = circle(b)
    return hypot(xb-xa, yb-ya) - ra - rb


def effective_size(targets, index):
    """Diameter + half the gap to the closest neighboring target (Eq. 1)."""
    target = targets[index]
    gap = min((edge_distance(target, other)
               for i, other in enumerate(targets) if i != index),
              default=float('inf'))
    return 2.*target[0] + gap/2.


def magnify(targets, trigger, cursor, scale=4.):
    """Return magnified circles in original order, preserving reference gaps.

    Each new circle uses the closest already placed target as its reference.
    Overlaps are resolved by moving outward along the reference direction to
    the first collision-free point. Already placed circles stay fixed.
    """
    if scale < 1.:
        raise ValueError('Magnification must be at least 1.')
    cx, cy = cursor
    result = [None] * len(targets)
    r, x, y = circle(targets[trigger])
    d = hypot(x-cx, y-cy)
    ux, uy = ((x-cx)/d, (y-cy)/d) if d else (1., 0.)
    # Keep the cursor-to-nearest-edge distance, including when inside a target.
    result[trigger] = (r*scale, x+ux*r*(scale-1), y+uy*r*(scale-1))
    placed = [trigger]
    order = sorted((i for i in range(len(targets)) if i != trigger),
                   key=lambda i: edge_distance(targets[trigger], targets[i]))
    for i in order:
        reference = min(placed, key=lambda j: edge_distance(targets[i], targets[j]))
        r, x, y = circle(targets[i])
        _, ox, oy = circle(targets[reference])
        mr, mx, my = result[reference]
        d = hypot(x-ox, y-oy)
        ux, uy = ((x-ox)/d, (y-oy)/d) if d else (1., 0.)
        radius = r*scale
        offset = max(radius+mr, radius+mr+edge_distance(targets[i], targets[reference]))
        # Project forbidden intersections onto the ray. Jump beyond each
        # intersecting circle; offset increases, so this always terminates.
        while True:
            next_offset = offset
            for j in placed:
                rr, xx, yy = result[j]
                vx, vy = xx-mx, yy-my
                along = vx*ux + vy*uy
                across2 = max(0., vx*vx + vy*vy - along*along)
                combined = radius + rr
                if across2 >= combined*combined:
                    continue
                half = (combined*combined - across2)**.5
                if along-half+1e-9 < offset < along+half-1e-9:
                    next_offset = max(next_offset, along+half+1e-8)
            if next_offset == offset:
                break
            offset = next_offset
        result[i] = (radius, mx+ux*offset, my+uy*offset)
        placed.append(i)
    return result
