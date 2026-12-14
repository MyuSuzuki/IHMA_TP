#!/usr/bin/env python3
# -*- coding: utf-8 -*-


"""
Drives "Fitts with distractors" experiment.

see <http://iihm.imag.fr/blanch/projects/distractors/>
"""


# imports ####################################################################

from pathlib import Path
from random import shuffle
import sys

# Keep the supplied driver at the repository root, next to the recorded logs.
sys.path.insert(0, str(Path(__file__).resolve().parent / "fitts"))

from experiment import Experiment
from techniques import BubbleCursor, BubbleLens

MyTechnique = BubbleLens


# trials #####################################################################

tasks = []
for d in range(4):
	R = .6/(2**d)
	for ID in [3, 4, 5]:
		for A in [511, 1023]:
			tasks.append((ID, R, A))
shuffle(tasks)

TRAINING_LEN = 12
Techniques = [MyTechnique, BubbleCursor]
l = len(Techniques)
i = 1

def trials(N=2):
	for Technique in (Techniques*2)[(i%l):(i%l)+l]:
		for task in tasks[:TRAINING_LEN]:
			yield Technique, task, True
		yield u"Fin de l'entrainement, début de l'enregistrement."
		for _ in range(N):
			for task in tasks:
				yield Technique, task, False
			yield u""
		yield u"Changement de technique, préparez vous pour l'entrainement..."

if __name__ == "__main__":
	experiment = Experiment(trials())
	experiment.run()
