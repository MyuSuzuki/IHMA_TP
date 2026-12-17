"""Marking menu checks without opening a GL window."""

import unittest

from marking_menu import MarkingMenu, corners, recognise, sector

COLORS = ['Rouge', 'Orange', 'Jaune', 'Vert', 'Cyan', 'Bleu', 'Violet', 'Gris']
MENU = [('Couleur', COLORS), 'Dupliquer', ('Taille', ['x2', '+25%', '/2', '-25%']),
        'Hasard', 'Supprimer', 'Annuler', 'Deplacer', 'Restaurer']


def line(start, end, steps=10):
    (x0, y0), (x1, y1) = start, end
    return [(x0+(x1-x0)*i/steps, y0+(y1-y0)*i/steps) for i in range(steps+1)]


class SectorTests(unittest.TestCase):
    def test_eight_directions(self):
        # y points down: up is item 0, then clockwise
        self.assertEqual(sector(0, -50, 8), 0)
        self.assertEqual(sector(50, -50, 8), 1)
        self.assertEqual(sector(50, 0, 8), 2)
        self.assertEqual(sector(0, 50, 8), 4)
        self.assertEqual(sector(-50, 0, 8), 6)
        self.assertEqual(sector(-50, -50, 8), 7)

    def test_whole_sector_selects_the_item(self):
        self.assertEqual(sector(15, -50, 8), 0)
        self.assertEqual(sector(-15, -50, 8), 0)

    def test_dead_zone(self):
        self.assertIsNone(sector(5, 5, 8))


class RecognitionTests(unittest.TestCase):
    def test_straight_mark_has_no_corner(self):
        self.assertEqual(corners(line((0, 0), (0, -100))), [])

    def test_mark_with_one_corner(self):
        points = line((0, 0), (0, -100)) + line((0, -100), (100, -100))[1:]
        self.assertEqual(corners(points), [10])

    def test_one_level_mark(self):
        self.assertEqual(recognise(MENU, line((0, 0), (0, 100))), ['Supprimer'])

    def test_two_level_mark(self):
        points = line((0, 0), (0, -100)) + line((0, -100), (0, 0))[1:]
        self.assertEqual(recognise(MENU, points), ['Couleur', 'Cyan'])

    def test_mark_ending_on_a_submenu_is_cancelled(self):
        self.assertIsNone(recognise(MENU, line((0, 0), (0, -100))))

    def test_too_short_mark_is_cancelled(self):
        self.assertIsNone(recognise(MENU, line((0, 0), (5, 0))))


class MenuTests(unittest.TestCase):
    def test_expert_mark_without_waiting(self):
        menu = MarkingMenu(MENU)
        menu.press(0, 0)
        for x, y in line((0, 0), (100, -100))[1:]:
            menu.move(x, y)
            menu.idle(.01)
        self.assertFalse(menu.visible)
        self.assertEqual(menu.release(), ['Dupliquer'])
        self.assertFalse(menu.open)

    def test_menu_appears_after_waiting(self):
        menu = MarkingMenu(MENU)
        menu.press(0, 0)
        menu.idle(.1)
        self.assertFalse(menu.visible)
        menu.idle(.3)
        self.assertTrue(menu.visible)

    def test_novice_selection_through_a_submenu(self):
        menu = MarkingMenu(MENU)
        menu.press(0, 0)
        menu.idle(.3)
        menu.move(100, 0)
        menu.idle(.3)  # pause on 'Taille' opens its submenu at (100, 0)
        self.assertEqual(len(menu.levels), 2)
        menu.move(100, 60)
        self.assertEqual(menu.release(), ['Taille', '/2'])

    def test_release_in_dead_zone_cancels(self):
        menu = MarkingMenu(MENU)
        menu.press(0, 0)
        menu.idle(.3)
        self.assertIsNone(menu.release())


if __name__ == '__main__':
    unittest.main()
