"""Geometry, triggering and selection checks without opening a GL window."""

import importlib.util
from pathlib import Path
from collections import Counter
import random
import sys
import types
import unittest
from unittest.mock import Mock, patch

from bubble_lens import KinematicTrigger, circle, edge_distance, effective_size, magnify
from task import Task, distance_2d


def technique_class(name='BubbleLens'):
    graphics = types.ModuleType('graphics')
    for draw_name in ('draw_target', 'draw_cursor', 'draw_task', 'draw_lens'):
        setattr(graphics, draw_name, lambda *args, **kwargs: None)
    spec = importlib.util.spec_from_file_location(
        'tested_techniques', Path(__file__).with_name('techniques.py'))
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, graphics=graphics):
        spec.loader.exec_module(module)
    return getattr(module, name)


BubbleLens = technique_class()
BubbleCursor = technique_class('BubbleCursor')


class EvaluationTests(unittest.TestCase):
    def test_driver_preserves_supplied_protocol_for_two_techniques(self):
        experiment = types.ModuleType('experiment')
        experiment.Experiment = Mock()
        techniques = types.ModuleType('techniques')
        techniques.BubbleCursor, techniques.BubbleLens = BubbleCursor, BubbleLens
        path = Path(__file__).resolve().parents[1] / '02-test.py'
        spec = importlib.util.spec_from_file_location('tested_driver', path)
        driver = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, experiment=experiment, techniques=techniques), \
                patch.object(sys, 'path', list(sys.path)):
            spec.loader.exec_module(driver)
        experiment.Experiment.assert_not_called()
        trials = [trial for trial in driver.trials() if not isinstance(trial, str)]
        self.assertEqual(len(trials), 120)
        counts = Counter((technique.__name__, training) for technique, _, training in trials)
        for technique in ('BubbleLens', 'BubbleCursor'):
            self.assertEqual(counts[technique, True], 12)
            self.assertEqual(counts[technique, False], 48)
            recorded = Counter(task for cls, task, training in trials
                               if cls.__name__ == technique and not training)
            self.assertEqual(len(recorded), 24)
            self.assertEqual(set(recorded.values()), {2})

    def test_goal_has_one_geometric_representation_in_all_test_conditions(self):
        for ID in (3, 4, 5):
            for density in (.6, .3, .15, .075):
                for amplitude in (511, 1023):
                    task = Task(ID, density, amplitude)
                    copies = sum(circle(target) == circle(task.target)
                                 for target in task.distractors)
                    self.assertEqual(copies, 1, (ID, density, amplitude))

    def test_bubble_feedback_uses_two_distinct_nearest_targets(self):
        targets = [(2., 0., 0.), (2., 10., 0.), (2., 20., 0.)]
        distances = ([0., 10., 20.], {0.: [0], 10.: [1], 20.: [2]})
        for x in (-3., 0., 5., 9., 10., 15., 20., 31.):
            cursor = BubbleCursor(targets, distances, distance_2d, 2, X=x)
            nearest = cursor.closest_2()
            expected = sorted(targets, key=lambda target: distance_2d(x, 0., *target))[:2]
            self.assertEqual([target for target, _ in nearest], expected)


class GeometryTests(unittest.TestCase):
    def test_effective_sizes_from_paper(self):
        for width in (4., 8., 16.):
            for spacing in (0., width/2., width):
                targets = [(width/2., 0., 0.), (width/2., width+spacing, 0.)]
                self.assertEqual(effective_size(targets, 0), width+spacing/2.)
        self.assertEqual(effective_size([(2., 0., 0.)], 0), float('inf'))

    def test_reference_gaps_and_cursor_distance_are_preserved(self):
        targets = [(2., 0., 0.), (2., 6., 0.), (2., 12., 0.)]
        cursor = (-5., 0.)
        enlarged = magnify(targets, 0, cursor)
        self.assertAlmostEqual(distance_2d(*cursor, *targets[0]),
                               distance_2d(*cursor, *enlarged[0]))
        for a, b in ((0, 1), (1, 2)):
            self.assertAlmostEqual(edge_distance(targets[a], targets[b]),
                                   edge_distance(enlarged[a], enlarged[b]))

    def test_dense_grid_and_irregular_layout_do_not_overlap(self):
        rng = random.Random(7)
        layouts = [[(2., x*6., y*6.) for x in range(-3, 4) for y in range(-3, 4)]]
        irregular = []
        while len(irregular) < 60:
            target = (rng.uniform(1., 5.), rng.uniform(-70, 70), rng.uniform(-70, 70))
            if all(edge_distance(target, other) >= 0 for other in irregular):
                irregular.append(target)
        layouts.append(irregular)
        for targets in layouts:
            enlarged = magnify(targets, 0, (-3., -3.))
            for i, target in enumerate(enlarged):
                self.assertEqual(target[0], 4*targets[i][0])
                for other in enlarged[:i]:
                    self.assertGreaterEqual(edge_distance(target, other), -1e-7)


class TriggerTests(unittest.TestCase):
    def feed(self, trigger, speeds, step=.01):
        for speed in speeds:
            trigger.update(speed, step)

    def test_ballistic_peak_alone_does_not_ready_lens(self):
        trigger = KinematicTrigger()
        self.feed(trigger, list(range(0, 1000, 50))+list(range(1000, -1, -50))+[0]*30)
        self.assertFalse(trigger.ready)

    def test_corrective_peak_readies_lens_at_different_event_rates(self):
        profile = (list(range(0, 1000, 50))+list(range(1000, -1, -50))
                   + [0]*10 + list(range(0, 300, 30))
                   + list(range(300, -1, -30)) + [0]*30)
        for subdivisions in (1, 2, 5):
            trigger = KinematicTrigger()
            self.feed(trigger, [speed for speed in profile for _ in range(subdivisions)],
                      .01/subdivisions)
            self.assertTrue(trigger.ready)
            self.assertEqual(trigger.peaks, 2)


class SelectionTests(unittest.TestCase):
    def make(self, targets, **kwargs):
        return BubbleLens(targets, ([], {}), distance_2d, 2, **kwargs)

    def test_lens_requires_all_three_trigger_conditions(self):
        targets = [(2., 0., 0.), (2., 6., 0.)]
        lens = self.make(targets, X=-5.)
        lens._try_activate()
        self.assertFalse(lens.active)
        lens.trigger.ready = True
        lens.X = -20.
        lens._try_activate()
        self.assertFalse(lens.active)
        lens.X = -5.
        lens._try_activate()
        self.assertTrue(lens.active)
        large = self.make([(8., 0., 0.), (8., 20., 0.)])
        large.trigger.ready = True
        large._try_activate()
        self.assertFalse(large.active)

    def test_clicking_moved_neighbor_returns_original_center_and_resets(self):
        targets = [(2., 0., 0.), (2., 6., 0.), (2., 12., 0.)]
        lens = self.make(targets, X=-5.)
        lens.trigger.ready = True
        lens._try_activate()
        _, lens.X, lens.Y = lens.lens_targets[1]
        self.assertNotEqual((lens.X, lens.Y), targets[1][1:])
        self.assertEqual(lens.pick(), targets[1][1:])
        self.assertFalse(lens.active)
        self.assertFalse(lens.trigger.ready)

    def test_leaving_lens_resets_and_distant_click_is_not_snapped(self):
        lens = self.make([(2., 0., 0.), (2., 6., 0.)], X=-5.)
        lens.trigger.ready = True
        lens._try_activate()
        lens.motion(1000./lens.dP(1., 0.)[0], 0., .1)
        self.assertFalse(lens.active)
        self.assertEqual(lens.pick(), (lens.X, lens.Y))

    def test_hidden_magnified_target_cannot_be_selected(self):
        lens = self.make([(2., 0., 0.), (2., 6., 0.)], X=249.)
        lens.lens_center = (0., 0.)
        lens.lens_indices = [0, 1]
        lens.lens_targets = [(8., 0., 0.), (8., 260., 0.)]
        self.assertEqual(lens.pick(), (249., 0.))


if __name__ == '__main__':
    unittest.main()
