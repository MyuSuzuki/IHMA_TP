"""
Some pointing techniques implementation:
- Flat is normal pointing without acceleration
- BubbleCursor is the bubble cursor technique
- BubbleLens adds automatic magnification for small, dense targets
(see the paper for the proper references)

see <http://iihm.imag.fr/blanch/projects/distractors/>
"""


# imports ####################################################################

from math import hypot

from constants import PX_PER_PT
from graphics import draw_target, draw_cursor, draw_task, draw_lens
from bubble_lens import KinematicTrigger, circle, effective_size, magnify

	
# flat technique #############################################################

def indicies(distance, X, Y, sorted_keys):
	Hc = distance(X, Y)
	i_min, i_max = 0, len(sorted_keys)
	for i, k in enumerate(sorted_keys):
		if k < Hc:
			i_min = max(i-1, i_min)
		elif k > Hc:
			i_max = min(i+2, i_max)
			break
	return slice(i_min, i_max)


class Flat(object):
	DEFAULT_GAIN = 2. # dX/dx
	DEFAULT_MARGIN = 4.

	def __init__(self, distractors, distances, distance, dimension,
	             origin=(0, 0, 0), margin=None, X=0., Y=0.):
		self.distractors = distractors
		self.distances = distances
		self.distance = distance
		self.dimension = dimension
		self.origin = origin
		self.margin = margin or self.DEFAULT_MARGIN
		self.X, self.Y = X, Y
		self.gain = self.DEFAULT_GAIN
		self.motion()

	
	# proximity tests
	
	def closest(self):
		X, Y = self.X, self.Y
		distractors = self.distractors
		sorted_keys, distances = self.distances
		distance = self.distance

		D0 = distractors[0]
		L0 = distance(X, Y, *D0)
		for k in sorted_keys[indicies(distance, X, Y, sorted_keys)]:
			for i in distances[k]:
				D = distractors[i]
				L = distance(X, Y, *D)
				if L < L0:
					D0, L0 = D, L
		return D0, L0
	
	def closest_2(self):
		X, Y = self.X, self.Y
		distractors = self.distractors
		sorted_keys, distances = self.distances
		distance = self.distance

		D0 = distractors[0]
		L0 = distance(X, Y, *D0)
		D1 = distractors[1]
		L1 = distance(X, Y, *D1)
		if L1 < L0:
			D0, L0, D1, L1 = D1, L1, D0, L0
		for k in sorted_keys[indicies(distance, X, Y, sorted_keys)]:
			for i in distances[k]:
				D = distractors[i]
				if D == D0 or D == D1:
					continue
				L = distance(X, Y, *D)
				if L < L0:
					D1, L1 = D0, L0
					D0, L0 = D,  L
				elif L < L1:
					D1, L1 = D, L
		return (D0, L0), (D1, L1)


	# technique implementation
	
	def motion(self, dx=0, dy=0, dt=1.):
		dX, dY = self.dP(dx, dy)
		self.X += dX
		self.Y += dY
	
	def dP(self, dx, dy):
		return dx*PX_PER_PT*self.gain, dy*PX_PER_PT*self.gain
		
	def idle(self, duration):	
		pass

	def pick(self):
		return self.X, self.Y

	def feedback(self):
		D, L = self.closest()
		if L <= 0:
			draw_target(self.dimension, 
			            D[0]+self.margin, *D[1:])
	
	def cursor(self):
		draw_cursor(self.dimension, self.X, self.Y)

	def draw(self, task):
		self.feedback()
		draw_task(task)
		self.cursor()

	def __repr__(self):
		return self.__class__.__name__

	
# bubble cursor technique ####################################################

class BubbleCursor(Flat):
	def pick(self):
		D, _ = self.closest()
		return D[1:]

	def feedback(self):
		try:
			(D0, L0), (D1, L1) = self.closest_2()
		except IndexError:
			D0, L0 = self.closest()
			R0 = D0[0]
			R = L0 + 2.*R0
		else:
			R0 = D0[0]
			R = min(L0+2.*R0, L1)
		draw_target(self.dimension, R0+self.margin, *D0[1:])
		draw_target(self.dimension, R, self.X, self.Y)


# bubble lens technique ######################################################

class BubbleLens(BubbleCursor):
	"""Bubble Cursor with automatic 4x visual and motor magnification.

	Implements the same motion/pick/draw interface as the existing techniques.
	Picking a magnified circle returns its original target's center.
	"""
	DEFAULT_SCALE = 4.
	LENS_SIZE = 500.
	EDGE_THRESHOLD = 10.
	SIZE_THRESHOLD = 10.
	MAX_RADIUS = 100.

	def __init__(self, *args, scale=DEFAULT_SCALE, **kwargs):
		if scale < 1.:
			raise ValueError('Magnification must be at least 1.')
		self.scale = scale
		self.reset()
		super(BubbleLens, self).__init__(*args, **kwargs)

	def reset(self):
		self.trigger = KinematicTrigger()
		self.lens_center = None
		self.lens_targets = []
		self.lens_indices = []
		self._idle_duration = 0.

	@property
	def active(self):
		return self.lens_center is not None

	def _ranked(self):
		targets = self.lens_targets if self.active else self.distractors
		indexed = enumerate(targets)
		if self.active:
			cx, cy = self.lens_center
			half = self.LENS_SIZE/2.
			# Targets completely outside the clipped lens cannot be selected.
			indexed = ((i, target) for i, target in indexed
			           if hypot(max(0., abs(target[1]-cx)-half),
			                    max(0., abs(target[2]-cy)-half)) <= target[0])
		return sorted(indexed,
		              key=lambda item: self.distance(self.X, self.Y, *item[1]))

	def closest(self):
		_, target = self._ranked()[0]
		return target, self.distance(self.X, self.Y, *target)

	def closest_2(self):
		return tuple((target, self.distance(self.X, self.Y, *target))
		             for _, target in self._ranked()[:2])

	def motion(self, dx=0, dy=0, dt=1.):
		dX, dY = self.dP(dx, dy)
		self.X += dX
		self.Y += dY
		if self.active:
			cx, cy = self.lens_center
			if max(abs(self.X-cx), abs(self.Y-cy)) >= self.LENS_SIZE/2.:
				self.reset()
			return
		if dx or dy:
			duration = max(.001, dt-self._idle_duration)
			self._idle_duration = 0.
			self.trigger.update(hypot(dX, dY)/duration, duration)
			self._try_activate()
		else:
			self._idle_duration = 0.

	def idle(self, duration):
		if not self.active:
			self.trigger.update(0., max(0., duration-self._idle_duration))
			self._idle_duration = duration
			self._try_activate()

	def _try_activate(self):
		if not self.trigger.ready or not self.distractors:
			return
		index, target = self._ranked()[0]
		if self.distance(self.X, self.Y, *target) >= self.EDGE_THRESHOLD:
			return
		if effective_size(self.distractors, index) >= self.SIZE_THRESHOLD:
			return
		self.lens_center = self.X, self.Y
		self.lens_indices = [i for i, target in enumerate(self.distractors)
		                     if self.distance(self.X, self.Y, *target) <= self.LENS_SIZE/2.]
		local = [self.distractors[i] for i in self.lens_indices]
		self.lens_targets = magnify(local, self.lens_indices.index(index),
		                            self.lens_center, self.scale)

	def pick(self):
		if not self.distractors:
			return self.X, self.Y
		index, target = self._ranked()[0]
		if self.distance(self.X, self.Y, *target) > self.MAX_RADIUS:
			point = self.X, self.Y
		else:
			if self.active:
				target = self.distractors[self.lens_indices[index]]
			_, x, y = circle(target)
			point = x, y
		self.reset()
		return point

	def feedback(self):
		ranked = self._ranked()
		if not ranked:
			return
		_, target = ranked[0]
		distance = self.distance(self.X, self.Y, *target)
		if distance > self.MAX_RADIUS:
			return
		radius = distance + 2.*target[0]
		if len(ranked) > 1:
			radius = min(radius, self.distance(self.X, self.Y, *ranked[1][1]))
		draw_target(self.dimension, min(self.MAX_RADIUS, max(0., radius)), self.X, self.Y)
		draw_target(self.dimension, target[0]+self.margin, *target[1:])

	def draw(self, task):
		if not self.active:
			return super(BubbleLens, self).draw(task)
		draw_task(task)
		draw_lens(self, task)
		self.cursor()
