import csv
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import analyze


class ZemaxModelTests(unittest.TestCase):
    def test_xy_grid_broadcasts_like_individual_points(self):
        x = np.array([-2., 0., 3.])[:, None]
        y = np.array([0., 1.])
        grid = analyze.eta(rx_um=x, ry_um=y)
        expected = np.exp(-(x**2 + y**2) / 5.2**2)
        np.testing.assert_allclose(grid, expected, atol=1e-14, rtol=0)

    def test_nominal_and_gaussian_limits(self):
        self.assertAlmostEqual(float(analyze.eta()), 1.0, places=12)
        self.assertAlmostEqual(float(analyze.eta(rx_um=2)), np.exp(-(2 / 5.2) ** 2), places=12)

    def test_vectorized_samples_are_finite_and_physical(self):
        z = np.linspace(-100, 100, 401)
        value = analyze.eta(z_um=z)
        self.assertEqual(value.shape, z.shape)
        self.assertTrue(np.isfinite(value).all())
        self.assertTrue(((value > 0) & (value <= 1)).all())

    def test_invalid_optical_domains_are_rejected(self):
        cases = ({'nm': 0}, {'nm': float('nan')}, {'n': 1}, {'wi': 0},
                 {'wf': -1}, {'gx_deg': float('inf')},
                 {'z_um': np.array([0.0, np.nan])})
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                analyze.eta(**kwargs)

    def test_spectrum_uses_diameter_not_radius(self):
        _, rows = analyze.spectrum_design()
        with (analyze.data / 'spectrum_design.csv').open(encoding='utf-8-sig') as f:
            saved = {(r['case'], r['policy']): float(r['MFD_um']) for r in csv.DictReader(f)}
        self.assertEqual(len(saved), 10)
        for case, nm, _, mfd, policy, *_ in rows:
            self.assertAlmostEqual(mfd, 2 * float(analyze.pop[case]['radius_um']))
            self.assertAlmostEqual(saved[case, policy], mfd)
            if nm == 1310:
                self.assertAlmostEqual(mfd, 9.2)

    def test_fixed_plane_spectrum_matches_existing_pop(self):
        _, rows = analyze.spectrum_design()
        fixed = [r for r in rows if r[4] == 'fixed_1550']
        self.assertEqual(len(fixed), 5)
        self.assertLess(max(abs(float(r[7]) - float(r[8])) for r in fixed), 0.005)

    def test_refocus_is_explicit_model_counterfactual(self):
        _, rows = analyze.spectrum_design()
        refocused = [r for r in rows if r[4] == 'refocused']
        self.assertEqual(len(refocused), 5)
        self.assertTrue(all(float(r[7]) >= 0.999999 for r in refocused))
        self.assertTrue(all(r[8] == '' and r[9] == '' for r in refocused))

    def test_correlated_ensemble_is_repeatable_and_bounded(self):
        args = (1530, 1.5009018872631796, 5.15, 5.15, False)
        first = analyze.correlated_tolerance(*args, seed=99, N=5000)
        second = analyze.correlated_tolerance(*args, seed=99, N=5000)
        self.assertEqual(first, second)
        self.assertEqual([r[0] for r in first], [-.75, -.5, 0., .5, .75])
        self.assertTrue(all(0 <= r[9] <= 1 for r in first))
        self.assertTrue(all(r[10] <= r[9] <= r[11] for r in first))

    def test_vectorized_optical_domain_checks(self):
        val = analyze.eta(nm=np.array([1310.0, 1550.0]), n=np.array([1.503, 1.500]), wi=np.array([4.6, 5.2]), wf=np.array([4.6, 5.2]))
        self.assertEqual(val.shape, (2,))
        int_wf = analyze.eta(wf=np.array([5, 6]))
        flt_wf = analyze.eta(wf=np.array([5.0, 6.0]))
        np.testing.assert_allclose(int_wf, flt_wf, atol=1e-15, rtol=0)
        int_all = analyze.eta(nm=np.array([1310, 1550]), wi=np.array([5, 6]), wf=np.array([5, 6]))
        flt_all = analyze.eta(nm=np.array([1310.0, 1550.0]), wi=np.array([5.0, 6.0]), wf=np.array([5.0, 6.0]))
        np.testing.assert_allclose(int_all, flt_all, atol=1e-15, rtol=0)
        with self.assertRaises(ValueError):
            analyze.eta(nm=np.array([1550.0, 0.0]))

    def test_saved_correlated_mc_uses_matched_1530_mfd(self):
        wave_cases, _ = analyze.spectrum_design()
        _, c_nm, c_idx, c_wi = wave_cases[2][:4]
        expected = analyze.correlated_tolerance(c_nm, c_idx, c_wi, c_wi, False)
        with (analyze.data / 'correlated_mc.csv').open(encoding='utf-8-sig') as f:
            saved = list(csv.DictReader(f))
        self.assertEqual(len(saved), len(expected))
        for row, exp in zip(saved, expected):
            self.assertAlmostEqual(float(row['P_le_05']), exp[9], places=6)


if __name__ == '__main__':
    unittest.main()
