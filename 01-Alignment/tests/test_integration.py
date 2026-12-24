import inspect
import unittest
from dataclasses import replace
from optical_alignment.native import seek
from optical_alignment.algorithms import ALGORITHMS, SearchContext, run_search
from optical_alignment.model import AlignmentConfig, MotionStage, OpticalPlant, create_scenario


class Regression(unittest.TestCase):
    def setUp(self):
        self.cfg = AlignmentConfig()
        self.scene = create_scenario(self.cfg, 4, 125)

    def test_faults(self):
        for changes, expected in [
                (dict(blackout=True),"no_light"),
                (dict(dropout_probability=1),"signal_dropout"),
                (dict(max_measurements=5),"measurement_limit"),
                (dict(sample_time_ms=60),"timeout"),
                (dict(drift_db_per_sample=2),"signal_drift")]:
            with self.subTest(expected=expected):
                result = run_search(replace(self.cfg,**changes),"coarse_fine",self.scene)
                self.assertFalse(result.success)
                self.assertEqual(result.failure_reason,expected)

    def test_hold_and_limit(self):
        s=MotionStage(self.cfg,[0.]*3,[0.]*3)
        s.move_absolute((8,0,0))
        self.assertEqual(s.position[0],1.5)
        self.assertEqual(s.limit_events,1)
        s.move_absolute((1,0,0))
        self.assertAlmostEqual(s.position[0],1+self.cfg.backlash_mm)
        self.assertEqual(s.position,s.move_absolute((1,0,0)))

    def test_scored_position(self):
        for key in ALGORITHMS:
            r=run_search(self.cfg,key,self.scene)
            self.assertAlmostEqual(r.ideal_final_power_dbm,OpticalPlant(self.cfg,self.scene.optimum).ideal_power_dbm(r.final_position))
            self.assertEqual((*r.final_position,r.final_power_dbm),r.trajectory[-1])
            self.assertEqual(r.samples,len(r.trajectory)+r.invalid_measurements)

    def test_interface(self):
        self.assertFalse(set(SearchContext.__annotations__) & {"meter","plant","optimum","scenario"})
        for fn in (*ALGORITHMS.values(),seek):
            for label in (".optimum",".plant","scenario.","reference_um"):
                self.assertNotIn(label,inspect.getsource(fn))

    def test_low_light(self):
        with self.assertRaisesRegex(RuntimeError,"未捕获"):
            seek((0.,0.,0.),lambda *_:-100,lambda *_:0)

    def test_drift(self):
        with self.assertRaisesRegex(RuntimeError,"漂移"):
            seek((0.,0.,0.),lambda p,tag: -1. if tag=="verify" else 0.,lambda *_:0)
