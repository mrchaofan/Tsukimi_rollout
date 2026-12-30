"""Synthetic camera, jaw and groom checks. No scene, real reference or user data."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

from check_surface import arcs, chin_chords
from fit_view import fit_view
from mask import compare


def observation(yaw=3, elevation=30, roll=-7):
    # Construct pixels independently via a camera position and an upright frame.
    a, e, r = np.deg2rad([yaw, elevation, roll])
    normal = np.array([np.sin(a)*np.cos(e), np.sin(e), np.cos(a)*np.cos(e)])
    right = np.array([np.cos(a), 0, -np.sin(a)])
    down = np.cross(right, normal)
    rot = np.array([[np.cos(r), -np.sin(r)], [np.sin(r), np.cos(r)]])
    xyz = np.random.default_rng(22).normal(size=(16, 3))*[36, 27, 15]
    xy = 3.4*(xyz @ np.array([right, down]).T) @ rot.T + [454, 315]
    points = [dict(id=str(i), group='g'+str(i//4), xyz=x.tolist(), uv=u.tolist(),
                   sigma=1, role='fit' if i < 15 else 'check')
              for i, (x, u) in enumerate(zip(xyz, xy))]
    return dict(view='synthetic', points=points)


class ViewTests(unittest.TestCase):
    def test_request_is_only_a_control(self):
        data = observation()
        data['requested'] = dict(yaw=15, elevation=43)
        run = subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('fit_view.py'))],
                             input=json.dumps(data), text=True, capture_output=True, check=True)
        fit = json.loads(run.stdout)
        self.assertEqual(fit['status'], 'ESTIMATE')
        free = fit['free']
        self.assertEqual(free['jacobian']['rank'], 6)
        for name, value in dict(yaw=3, elevation=30, roll=-7, scale=3.4).items():
            self.assertAlmostEqual(free[name], value, places=3)
        self.assertLess(free['fit_rms_px'], .001)
        self.assertLess(free['check_rms_px'], .001)
        self.assertGreater(fit['constrained']['fit_rms_px'], 5)
        for omit in fit['leave_out'].values():
            self.assertLess(omit['omitted_rms_px'], .002)
        data['requested'] = dict(elevation=-15)
        data['points'][-1]['uv'][0] += 50
        other = fit_view(data)
        self.assertEqual(other['free']['matrix'], free['matrix'])
        self.assertAlmostEqual(other['free']['check_rms_px'], 50, places=3)

    def test_profile_and_crop(self):
        data = observation(-83, -16, 3)
        for p in data['points']:
            p['uv'] = [2*u - 101.5 for u in p['uv']]
            p['sigma'] *= 2
        fit = fit_view(data)['free']
        self.assertAlmostEqual(fit['yaw'], -83, places=3)
        self.assertAlmostEqual(fit['elevation'], -16, places=3)
        self.assertAlmostEqual(fit['scale'], 6.8, places=3)

    def test_missing_or_ambiguous(self):
        data = observation()
        data['points'] = data['points'][:4]
        self.assertEqual(fit_view(data)['status'], 'INSUFFICIENT')
        data = observation()
        for p in data['points']:
            p['xyz'][2] = 0
        self.assertEqual(fit_view(data)['status'], 'INSUFFICIENT')
        pole = fit_view(observation(0, 90))
        self.assertEqual(pole['status'], 'INSUFFICIENT')
        self.assertIsNone(pole['free']['yaw'])
        self.assertIsNone(pole['free']['roll'])
        self.assertAlmostEqual(pole['free']['elevation'], 90, places=3)
        data = observation()
        data['points'].append(data['points'][0])
        with self.assertRaises(ValueError):
            fit_view(data)

    def test_inconsistent_feature_group(self):
        data = observation()
        for p in data['points'][:4]:
            p['uv'][0] += 17
        omitted = fit_view(data)['leave_out']['g0']
        self.assertLess(omitted['fit_rms_px'], .001)
        self.assertAlmostEqual(omitted['omitted_rms_px'], 17, places=3)

    def test_chin_position_and_width(self):
        arc = np.array([[-6, 1], [-3, 5], [-1, 6], [1, 6], [3, 5], [6, 1]])
        ref, moved, narrow = [chin_chords(a, [1, 2, 6]) for a in
                              (arc, arc+[0, -2], arc*[.5, 1])]
        self.assertEqual(moved['bottom_v'], ref['bottom_v']-2)
        self.assertEqual(ref['rows'][0]['width'], 6)
        self.assertEqual(moved['rows'][1]['width'], ref['rows'][1]['width'])
        self.assertEqual(narrow['rows'][0]['width'], 3)
        self.assertEqual(narrow['bottom_v'], ref['bottom_v'])
        self.assertIsNone(narrow['rows'][2])
        ambiguous = [[0, 0], [1, 6], [2, 2], [3, 7], [4, 0]]
        self.assertIsNone(chin_chords(ambiguous, [3])['rows'][0])
        self.assertGreater(arcs(arc, arc*[.5, 1], .01)['max_px'], .5)

    def test_gaps_outside_protected_part(self):
        mask = np.full((10, 12), 255, np.uint8)
        mask[:, 5] = 0
        zero = np.zeros_like(mask)
        original = zero.copy()
        original[:, 5] = 255
        single, scattered = original.copy(), original.copy()
        single[2:6, 9] = 255
        scattered[1:9:2, 9] = 255
        a, b, c = [compare(zero, image, mask)[1] for image in (original, single, scattered)]
        self.assertEqual(a['model_px'], 0)
        self.assertEqual(b['model_px'], c['model_px'])
        self.assertEqual((b['extra']['largest_px'], c['extra']['largest_px']), (4, 1))
        original[:, 6] = 255
        self.assertEqual(compare(zero, original, mask)[1]['model_px'], 10)


if __name__ == '__main__':
    unittest.main()
