"""Hierarchical marking menu (Kurtenbach & Buxton, 1993).

Novice mode: press and wait, the menu appears around the press point.
Pausing on an item that has a submenu opens it at the cursor.
Expert mode: draw the mark without waiting; it is recognised on release.

An item is either a label (leaf) or a (label, items) tuple (submenu).
Item 0 is at the top, the next ones follow clockwise (y axis points down).
"""

from math import atan2, cos, hypot, pi, sin

PRESS_DELAY = .3   # s without moving before the menu is shown
DEAD_ZONE = 20.    # px around the menu centre where nothing is selected
CORNER = 25.       # px, minimal deviation for a corner in a mark


def label(item):
    return item if isinstance(item, str) else item[0]


def children(item):
    return None if isinstance(item, str) else item[1]


def direction(index, count):
    """Unit vector pointing to item `index` of a menu of `count` items."""
    angle = 2*pi*index/count
    return sin(angle), -cos(angle)


def sector(dx, dy, count):
    """Index of the item whose direction is the closest to (dx, dy).

    Like the bubble cursor, the whole angular sector selects the item.
    """
    if hypot(dx, dy) < DEAD_ZONE:
        return None
    angle = atan2(dx, -dy)
    return round(angle*count/(2*pi)) % count


def segment_distance(point, a, b):
    (x, y), (ax, ay), (bx, by) = point, a, b
    dx, dy = bx-ax, by-ay
    length2 = dx*dx + dy*dy
    t = 0. if not length2 else max(0., min(1., ((x-ax)*dx + (y-ay)*dy)/length2))
    return hypot(x-ax-t*dx, y-ay-t*dy)


def corners(points):
    """Indices where the stroke changes direction (Douglas-Peucker)."""
    best, index = 0., None
    for i in range(1, len(points)-1):
        d = segment_distance(points[i], points[0], points[-1])
        if d > best:
            best, index = d, i
    if best < CORNER:
        return []
    return (corners(points[:index+1]) + [index]
            + [index+i for i in corners(points[index:])])


def recognise(items, points):
    """Labels selected by a mark, or None if it does not end on a leaf."""
    keys = [0] + corners(points) + [len(points)-1]
    path = []
    for a, b in zip(keys, keys[1:]):
        if items is None:
            return None
        (x0, y0), (x1, y1) = points[a], points[b]
        index = sector(x1-x0, y1-y0, len(items))
        if index is None:
            return None
        path.append(label(items[index]))
        items = children(items[index])
    return path if items is None else None


class MarkingMenu:
    def __init__(self, items):
        self.items = items
        self.close()

    def close(self):
        self.stroke = []
        self.levels = []   # (items, centre) of each opened menu
        self.path = []     # labels of the opened submenus
        self.visible = False
        self.paused = False

    @property
    def open(self):
        return bool(self.stroke)

    def press(self, x, y):
        self.close()
        self.stroke = [(x, y)]
        self.levels = [(self.items, (x, y))]

    def move(self, x, y):
        if self.open:
            self.stroke.append((x, y))
            self.paused = False

    def idle(self, duration):
        """Called with the time elapsed since the last move."""
        if not self.open or self.paused or duration < PRESS_DELAY:
            return
        self.paused = True
        self.visible = True
        index = self.selection()
        if index is not None:
            items, _ = self.levels[-1]
            if children(items[index]) is not None:
                self.path.append(label(items[index]))
                self.levels.append((children(items[index]), self.stroke[-1]))

    def selection(self):
        """Index of the highlighted item of the current menu, or None."""
        items, (cx, cy) = self.levels[-1]
        x, y = self.stroke[-1]
        return sector(x-cx, y-cy, len(items))

    def release(self):
        """Selected labels (e.g. ['Couleur', 'Rouge']), or None if cancelled."""
        path = None
        if not self.visible:
            path = recognise(self.items, self.stroke)
        else:
            index = self.selection()
            items, _ = self.levels[-1]
            if index is not None and children(items[index]) is None:
                path = self.path + [label(items[index])]
        self.close()
        return path
