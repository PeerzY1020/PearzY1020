from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from optical_alignment.algorithms import ALGORITHMS, run_search
from optical_alignment.experiment import run_benchmark, summarize
from optical_alignment.model import AlignmentConfig, OpticalPlant, create_scenario


class OpticalAlignmentTests(unittest.TestCase):
    def test_peak_is_at_hidden_optimum(self):
        config = AlignmentConfig(noise_db=0.0, dropout_probability=0.0)
        optimum = (0.3, -0.2, 0.1)
        plant = OpticalPlant(config, optimum)
        self.assertAlmostEqual(plant.ideal_power_dbm(optimum), config.peak_power_dbm, places=10)
        self.assertLess(plant.ideal_power_dbm((0.8, -0.2, 0.1)), config.peak_power_dbm)

    def test_all_algorithms_return_valid_result(self):
        config = AlignmentConfig(noise_db=0.02, dropout_probability=0.0)
        scenario = create_scenario(config, 0, 42)
        for algorithm in ALGORITHMS:
            result = run_search(config, algorithm, scenario)
            self.assertGreater(result.samples, 0)
            self.assertLessEqual(result.samples, config.max_measurements)
            self.assertGreaterEqual(result.loss_db, 0.0)

    def test_benchmark_is_reproducible(self):
        config = AlignmentConfig(noise_db=0.02, dropout_probability=0.0)
        first = summarize(run_benchmark(config, trials=8, seed=123))
        second = summarize(run_benchmark(config, trials=8, seed=123))
        self.assertEqual(first, second)

    def test_coarse_fine_meets_phase_one_goal_on_seeded_sample(self):
        config = AlignmentConfig()
        successes = 0
        for trial_id in range(100):
            scenario = create_scenario(config, trial_id, 20261224 + trial_id * 104729)
            result = run_search(config, "coarse_fine", scenario)
            successes += result.success
        self.assertGreaterEqual(successes / 100, 0.95)


if __name__ == "__main__":
    unittest.main()

