import random
import unittest
from optical_alignment.model import AlignmentConfig, MotionStage

def stage(gap=.018):
    return MotionStage(AlignmentConfig(backlash_mm=gap), [0.]*3, [0.]*3)

class Backlash(unittest.TestCase):
    def test_bad_move_is_atomic(self):
        for target in [(0.1, float("nan"), 0), (1, 2), (1, 2, 0, 0), (0, 0, float("inf"))]:
            with self.subTest(target=target):
                motor = stage()
                with self.assertRaises(ValueError):
                    motor.move_absolute(target)
                self.assertEqual(motor, stage())
        with self.assertRaises(ValueError):
            stage().move_relative((0, 0, 0, 1))

    def test_split_and_single(self):
        for sign in (-1,1):
            a,b=stage(),stage()
            def move(s,x):return s.move_absolute((sign*x,0,0))[0]*sign
            for s in (a,b):move(s,.100)
            self.assertAlmostEqual(move(a,.095),.100)
            self.assertAlmostEqual(move(a,.090),move(b,.090))
            self.assertAlmostEqual(move(a,.082),.100)
            self.assertAlmostEqual(move(a,.080),.098)
            self.assertAlmostEqual(move(a,.079),move(b,.079))
            self.assertAlmostEqual(move(a,.079),.097)
    def test_partial_reverse_and_hold(self):
        a=stage()
        for x,y in [(.1,.1),(.095,.1),(.099,.1),(.099,.1),(.08,.098),(.09,.098),(.10,.10)]:
            self.assertAlmostEqual(a.move_absolute((x,0,0))[0],y)
    def test_no_overshoot(self):
        rng=random.Random(542)
        for gap in (0,.004,.012,.018):
            a=stage(gap)
            for _ in range(5000):
                pos,cmd=a.position,a.commanded_position
                a.move_relative(tuple(rng.uniform(-.05,.05) for _ in range(3)))
                for c,x,cc,xx in zip(cmd,pos,a.commanded_position,a.position):
                    self.assertLessEqual(abs(xx-x),abs(cc-c)+1e-12)
                    self.assertGreaterEqual((xx-x)*(cc-c),-1e-15)
                    self.assertLessEqual(abs(xx-cc),gap+1e-12)
