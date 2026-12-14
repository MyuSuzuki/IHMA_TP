#!/usr/bin/env python3
"""Free Bubble Lens pointing, using window mouse events; no recorded trials.

Run from the repository root: python demo.py
The motion clock is used only for the technique's automatic triggering.
"""

from pathlib import Path
from random import choice, shuffle, uniform
import sys
from time import perf_counter
from types import SimpleNamespace

from OpenGL.GL import *
from OpenGL.GLUT import *

sys.path.insert(0, str(Path(__file__).resolve().parent / 'fitts'))


def create_scene():
    from task import distance_2d

    targets = []
    radii = [2., 3., 4., 6., 10., 16., 24.] * 20
    shuffle(radii)
    for radius in radii:
        for _ in range(1000):
            x = uniform(-470.+radius, 470.-radius)
            y = uniform(-245.+radius, 245.-radius)
            if all(distance_2d(x, y, *other) >= radius+2. for other in targets):
                targets.append((radius, x, y))
                break
        else:
            raise RuntimeError('Impossible de placer les points sans chevauchement.')
    distances = {}
    for index, (_, x, y) in enumerate(targets):
        distances.setdefault(distance_2d(x, y), []).append(index)
    return SimpleNamespace(dimension=2, distance=distance_2d,
                           distractors=targets, target=choice(targets),
                           distances=(sorted(distances), distances))


class PointingDemo:
    WIDTH, HEIGHT = 1000, 700

    def __init__(self):
        # graphics compiles its shaders on import, after creating the GL context.
        from graphics import draw_text
        from techniques import BubbleLens

        self.draw_text = draw_text
        self.scene = create_scene()
        self.technique = BubbleLens(self.scene.distractors, self.scene.distances,
                                    self.scene.distance, self.scene.dimension)
        self.width, self.height = self.WIDTH, self.HEIGHT
        self.scale = 1.
        self.last_motion = perf_counter()
        self.manual = False
        self.closed = False
        self.message = 'Visez la bulle rose et cliquez.'
        glutReshapeFunc(self.reshape)
        glutDisplayFunc(self.display)
        glutPassiveMotionFunc(self.motion)
        glutMotionFunc(self.motion)
        glutMouseFunc(self.mouse)
        glutKeyboardFunc(self.keyboard)
        glutTimerFunc(10, self.timer, 0)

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

    def display(self):
        glClear(GL_COLOR_BUFFER_BIT)
        self.technique.draw(self.scene)
        if self.technique.active:
            state = 'Lentille x4 : ' + ('ouverture manuelle' if self.manual else 'ouverture automatique')
        else:
            state = 'Visez la bulle rose. Les petites cibles peuvent etre agrandies en fin de mouvement.'
        self.draw_text('Bubble Lens - pointage libre\n' + state, -480, -320)
        self.draw_text(self.message + '\nClic : valider | L : lentille | R : reinitialiser | Echap : quitter',
                       -480, 290)
        glutSwapBuffers()

    def motion(self, x, y):
        x = (x-self.width/2.)/self.scale
        y = (y-self.height/2.)/self.scale
        dx, dy = x-self.technique.X, y-self.technique.Y
        if not (dx or dy):
            return
        now = perf_counter()
        factor = self.technique.dP(1., 0.)[0]
        self.technique.motion(dx/factor, dy/factor, max(.001, now-self.last_motion))
        self.last_motion = now
        if not self.technique.active:
            self.manual = False
        glutPostRedisplay()

    def mouse(self, button, state, x, y):
        if button != GLUT_LEFT_BUTTON or state != GLUT_DOWN:
            return
        self.motion(x, y)
        point = self.technique.pick()
        if self.scene.distance(*point, *self.scene.target) <= 0.:
            self.scene.target = choice([target for target in self.scene.distractors
                                        if target != self.scene.target])
            self.message = 'Cible atteinte. Cliquez sur la nouvelle bulle rose.'
        else:
            self.message = 'Visez la bulle rose : la cible reste la meme.'
        self.manual = False
        glutPostRedisplay()

    def keyboard(self, key, x, y):
        if key == b'\x1b':
            self.closed = True
            glutLeaveMainLoop()
            return
        if key.lower() == b'r':
            self.technique.reset()
            self.manual = False
            self.message = 'Visez la bulle rose et cliquez.'
        elif key.lower() == b'l':
            if self.technique.active:
                self.technique.reset()
                self.manual = False
            else:
                # Preview only: bypass kinematics, preserving the proximity and
                # effective-size checks used by the real technique.
                was_ready = self.technique.trigger.ready
                self.technique.trigger.ready = True
                self.technique._try_activate()
                self.manual = self.technique.active
                if not self.manual:
                    self.technique.trigger.ready = was_ready
                    self.message = 'Approchez une petite cible, puis appuyez sur L.'
        glutPostRedisplay()

    def timer(self, _):
        if self.closed:
            return
        self.technique.idle(perf_counter()-self.last_motion)
        glutPostRedisplay()
        glutTimerFunc(10, self.timer, 0)


def main():
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_RGBA | GLUT_DOUBLE)
    glutInitWindowSize(PointingDemo.WIDTH, PointingDemo.HEIGHT)
    glutCreateWindow(b'Bubble Lens - pointage libre')
    glutSetCursor(GLUT_CURSOR_NONE)
    demo = PointingDemo()
    glutMainLoop()


if __name__ == '__main__':
    main()
