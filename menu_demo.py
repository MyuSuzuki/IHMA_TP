#!/usr/bin/env python3
"""Marking menu acting on the bubble captured by the Bubble Lens.

Run from the repository root: python menu_demo.py
Press the left button and wait to show the menu (novice mode),
or draw the mark directly without waiting (expert mode).
"""

from math import cos, pi, sin
from pathlib import Path
from random import choice, uniform
import sys
from time import perf_counter
from types import SimpleNamespace

from OpenGL.GL import *
from OpenGL.GLUT import *

sys.path.insert(0, str(Path(__file__).resolve().parent / 'fitts'))

from constants import FEEDBACK_COLOR, TEXT_COLOR
from marking_menu import DEAD_ZONE, MarkingMenu, children, direction, label
from task import distance_2d

COLORS = {
    'Rouge': (.9, .2, .2, 1.), 'Orange': (1., .6, .1, 1.),
    'Jaune': (.95, .85, .1, 1.), 'Vert': (.2, .75, .3, 1.),
    'Cyan': (.1, .75, .85, 1.), 'Bleu': (.2, .4, .9, 1.),
    'Violet': (.6, .3, .85, 1.), 'Gris': (.7, .7, .7, 1.),
}
SIZES = {'x2': 2., '+25%': 1.25, '/2': .5, '-25%': .8}
MOVES = ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO']
MOVE_STEP = 40.

# Clockwise from the top.
MENU = [
    ('Couleur', list(COLORS)),
    'Dupliquer',
    ('Taille', list(SIZES)),
    'Hasard',
    'Supprimer',
    'Annuler',
    ('Deplacer', MOVES),
    'Restaurer',
]

LABEL_DISTANCE = 80.
MENU_COLOR = .9, .9, .9, .9


def create_bubbles():
    targets = []
    for radius in [3., 4., 6., 10., 16., 24.] * 10:
        for _ in range(1000):
            x = uniform(-470.+radius, 470.-radius)
            y = uniform(-245.+radius, 245.-radius)
            if all(distance_2d(x, y, *other) >= radius+2. for other in targets):
                targets.append((radius, x, y))
                break
    return targets, [choice(list(COLORS.values())) for _ in targets]


class MenuDemo:
    WIDTH, HEIGHT = 1000, 700

    def __init__(self):
        # graphics compiles its shaders on import, after creating the GL context.
        from graphics import draw_target, draw_lens, draw_text
        from techniques import BubbleLens

        self.draw_target, self.draw_lens, self.draw_text = draw_target, draw_lens, draw_text
        self.BubbleLens = BubbleLens
        self.initial = create_bubbles()
        self.targets, self.colors = list(self.initial[0]), list(self.initial[1])
        self.history = []
        self.menu = MarkingMenu(MENU)
        self.selected = None
        self.message = 'Appuyez et attendez pour voir le menu, ou tracez directement la marque.'
        self.width, self.height = self.WIDTH, self.HEIGHT
        self.scale = 1.
        self.last_motion = perf_counter()
        self.rebuild(0., 0.)
        glutReshapeFunc(self.reshape)
        glutDisplayFunc(self.display)
        glutPassiveMotionFunc(self.motion)
        glutMotionFunc(self.motion)
        glutMouseFunc(self.mouse)
        glutKeyboardFunc(self.keyboard)
        glutTimerFunc(10, self.timer, 0)

    def rebuild(self, x, y):
        """Recreate the technique after the bubbles changed."""
        distances = {}
        for index, (_, tx, ty) in enumerate(self.targets):
            distances.setdefault(distance_2d(tx, ty), []).append(index)
        self.technique = self.BubbleLens(self.targets, (sorted(distances), distances),
                                         distance_2d, 2, X=x, Y=y)

    def reshape(self, width, height):
        self.width, self.height = max(1, width), max(1, height)
        self.scale = min(self.width/self.WIDTH, self.height/self.HEIGHT)
        glViewport(0, 0, self.width, self.height)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        glOrtho(0, self.width, self.height, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        glTranslatef(self.width/2., self.height/2., 0.)
        glScalef(self.scale, self.scale, 1.)

    def to_scene(self, x, y):
        return (x-self.width/2.)/self.scale, (y-self.height/2.)/self.scale

    # drawing

    def display(self):
        glClear(GL_COLOR_BUFFER_BIT)
        technique = self.technique
        if self.menu.open and self.selected is not None:
            radius, x, y = self.targets[self.selected]
            self.draw_target(2, radius+4., x, y, color=FEEDBACK_COLOR)
        if technique.active:
            scene = SimpleNamespace(dimension=2, distractors=self.targets, target=None)
            self.draw_lens(technique, scene, self.colors)
        else:
            if not self.menu.open:
                technique.feedback()
            for target, color in zip(self.targets, self.colors):
                self.draw_target(2, *target, color=color)
        self.draw_menu()
        technique.cursor()
        self.draw_text('Marking menu + Bubble Lens\n' + self.message, -480, -320)
        self.draw_text('Clic gauche maintenu : menu | Echap : quitter', -480, 310)
        glutSwapBuffers()

    def draw_menu(self):
        menu = self.menu
        if not menu.open:
            return
        glLineWidth(2.)
        glColor(*TEXT_COLOR)
        glBegin(GL_LINE_STRIP)
        for point in menu.stroke:
            glVertex2f(*point)
        glEnd()
        if not menu.visible:
            return
        items, (cx, cy) = menu.levels[-1]
        glBegin(GL_LINE_LOOP)
        for i in range(32):
            glVertex2f(cx+DEAD_ZONE*cos(2*pi*i/32), cy+DEAD_ZONE*sin(2*pi*i/32))
        glEnd()
        highlighted = menu.selection()
        for index, item in enumerate(items):
            text = label(item) + (' >' if children(item) else '')
            dx, dy = direction(index, len(items))
            x, y = cx+LABEL_DISTANCE*dx, cy+LABEL_DISTANCE*dy
            half = 4.*len(text)+4.
            glColor(*(FEEDBACK_COLOR if index == highlighted else MENU_COLOR))
            glRectf(x-half, y-10., x+half, y+10.)
            self.draw_text(text, x-half+4., y+4.)

    # events

    def motion(self, x, y):
        x, y = self.to_scene(x, y)
        technique = self.technique
        if self.menu.open:
            self.menu.move(x, y)
            technique.X, technique.Y = x, y
        else:
            dx, dy = x-technique.X, y-technique.Y
            if not (dx or dy):
                return
            factor = technique.dP(1., 0.)[0]
            technique.motion(dx/factor, dy/factor, max(.001, perf_counter()-self.last_motion))
        self.last_motion = perf_counter()
        glutPostRedisplay()

    def mouse(self, button, state, x, y):
        if button != GLUT_LEFT_BUTTON:
            return
        self.motion(x, y)
        x, y = self.to_scene(x, y)
        if state == GLUT_DOWN:
            # The menu acts on the bubble captured by the bubble cursor.
            point = self.technique.pick()
            self.selected = next((i for i, (_, tx, ty) in enumerate(self.targets)
                                  if (tx, ty) == point), None)
            self.technique.X, self.technique.Y = x, y
            self.menu.press(x, y)
            self.last_motion = perf_counter()
        elif self.menu.open:
            mode = 'novice' if self.menu.visible else 'expert'
            path = self.menu.release()
            if path:
                self.message = ' > '.join(path) + ' (mode ' + mode + ')'
                self.apply(path)
            else:
                self.message = 'Menu annule.'
            self.rebuild(x, y)
        glutPostRedisplay()

    def apply(self, path):
        command, i = path[-1], self.selected
        if command == 'Annuler':
            if self.history:
                self.targets, self.colors = self.history.pop()
            return
        self.history.append((list(self.targets), list(self.colors)))
        if command == 'Restaurer':
            self.targets, self.colors = list(self.initial[0]), list(self.initial[1])
            return
        if i is None:
            self.history.pop()
            self.message = 'Aucune bulle sous le curseur.'
            return
        radius, x, y = self.targets[i]
        if path[0] == 'Couleur':
            self.colors[i] = COLORS[command]
        elif path[0] == 'Taille':
            self.targets[i] = (radius*SIZES[command], x, y)
        elif path[0] == 'Deplacer':
            dx, dy = direction(MOVES.index(command), len(MOVES))
            self.targets[i] = (radius, x+MOVE_STEP*dx, y+MOVE_STEP*dy)
        elif command == 'Dupliquer':
            self.targets.append((radius, x+2.*radius+10., y))
            self.colors.append(self.colors[i])
        elif command == 'Hasard':
            self.colors[i] = choice(list(COLORS.values()))
        elif command == 'Supprimer':
            del self.targets[i]
            del self.colors[i]

    def keyboard(self, key, x, y):
        if key == b'\x1b':
            glutLeaveMainLoop()

    def timer(self, _):
        idle = perf_counter()-self.last_motion
        if self.menu.open:
            self.menu.idle(idle)
        else:
            self.technique.idle(idle)
        glutPostRedisplay()
        glutTimerFunc(10, self.timer, 0)


def main():
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_RGBA | GLUT_DOUBLE)
    glutInitWindowSize(MenuDemo.WIDTH, MenuDemo.HEIGHT)
    glutCreateWindow(b'Marking menu - demo')
    glutSetCursor(GLUT_CURSOR_NONE)
    demo = MenuDemo()
    glutMainLoop()


if __name__ == '__main__':
    main()
