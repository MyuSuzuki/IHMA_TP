"""Keep libpointing callbacks away from the GLUT/OpenGL window thread."""

import importlib.util
from pathlib import Path
import sys
from threading import Thread, get_ident
import types
import unittest
from unittest.mock import Mock, patch


def load_experiment():
    gl = types.ModuleType('OpenGL.GL')
    glut = types.ModuleType('OpenGL.GLUT')
    for name in ('glutInit', 'glutInitDisplayMode', 'glutCreateWindow',
                 'glutSetCursor', 'glutTimerFunc', 'glutPostRedisplay'):
        setattr(glut, name, Mock())
    glut.GLUT_RGBA, glut.GLUT_DOUBLE, glut.GLUT_CURSOR_NONE = 0, 2, 0
    graphics = types.ModuleType('graphics')
    techniques = types.ModuleType('techniques')
    techniques.Flat = Mock()
    libpointing = types.ModuleType('libpointing')
    device = Mock()
    libpointing.PointingDevice = Mock(return_value=device)
    spec = importlib.util.spec_from_file_location(
        'tested_experiment_input', Path(__file__).with_name('experiment.py'))
    module = importlib.util.module_from_spec(spec)
    replacements = {'OpenGL.GL': gl, 'OpenGL.GLUT': glut,
                    'graphics': graphics, 'techniques': techniques,
                    'libpointing': libpointing}
    with patch.dict(sys.modules, replacements):
        spec.loader.exec_module(module)
    return module, device


class InputTests(unittest.TestCase):
    def setUp(self):
        self.module, self.device = load_experiment()
        self.experiment = self.module.Experiment.__new__(self.module.Experiment)
        self.experiment.finished = False
        self.experiment.state = Mock()
        self.experiment.init_input()
        self.callback = self.device.setCallback.call_args.args[0]
        self.module.glutTimerFunc.reset_mock()

    def test_native_callback_is_dispatched_on_window_thread_with_event_time(self):
        window_thread = get_ident()
        calls = []
        self.experiment.state.motion.side_effect = lambda *args: calls.append(
            ('motion', get_ident(), args))
        self.experiment.state.press.side_effect = lambda *args: calls.append(
            ('press', get_ident(), args))
        self.module.time = Mock(return_value=123.5)

        def native_events():
            self.callback(0, 7, -3, 1)
            self.callback(1, 0, 0, 0)

        worker = Thread(target=native_events)
        worker.start()
        worker.join(timeout=2.)
        self.assertFalse(worker.is_alive())
        self.assertEqual(calls, [])
        self.module.glutTimerFunc.assert_not_called()
        self.module.glutPostRedisplay.assert_not_called()

        self.experiment.poll_input(0)
        self.assertEqual(calls, [('motion', window_thread, (7, -3, 123.5)),
                                 ('press', window_thread, (123.5,))])
        self.assertEqual(self.experiment._l_button, 0)
        self.assertEqual(self.experiment.time, 123.5)

    def test_callbacks_and_polling_stop_after_window_closes(self):
        self.experiment.finished = True
        self.callback(0, 10, 10, 1)
        self.experiment.poll_input(0)
        self.assertTrue(self.experiment._input_events.empty())
        self.experiment.state.motion.assert_not_called()
        self.experiment.state.press.assert_not_called()
        self.module.glutTimerFunc.assert_not_called()


if __name__ == '__main__':
    unittest.main()
