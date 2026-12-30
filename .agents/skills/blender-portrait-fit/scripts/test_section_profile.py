"""Analytic section tests with synthetic triangles and distinct depth layers."""
import unittest

import numpy as np

from section_profile import section_profile


class SectionProfileTests(unittest.TestCase):
    def setUp(self):
        self.points = np.array([[-4, 0, -2], [4, 0, 2], [0, 4, 0]], float)
        self.faces = [[0, 1, 2]]

    def test_interpolate_tangent_and_absent(self):
        rows = section_profile(self.points, self.faces, [4, 1.25, 0, 4.01, 1.25])
        self.assertEqual(rows[0]['status'], 'MEASURED')
        self.assertEqual(rows[0]['width'], 0.)
        self.assertEqual(rows[1]['width'], 5.5)
        self.assertEqual(rows[2]['width'], 8.)
        self.assertEqual(rows[3]['status'], 'MISSING')
        self.assertIsNone(rows[3]['width'])
        self.assertEqual(rows[1], rows[4])

    def test_clip_inside_segment_both_endpoints_outside(self):
        a = section_profile(self.points, self.faces, [1], depth=(-.5, .75))[0]
        self.assertEqual((a['left'], a['right'], a['width']), (-1., 1.5, 2.5))
        self.assertEqual((a['left_z'], a['right_z']), (-.5, .75))
        self.assertEqual(section_profile(self.points, self.faces, [1], depth=(0, 0))[0]['width'], 0.)
        self.assertIsNone(section_profile(self.points, self.faces, [1], depth=(2, 3))[0]['width'])

    def test_layers_and_triangle_subsets(self):
        rear = self.points.copy()
        rear[:, 2] = -6
        rear[:, 0] *= 2
        both = np.vstack((self.points, rear))
        faces = [[0, 1, 2], [3, 4, 5]]
        self.assertEqual(section_profile(both, faces, [2])[0]['width'], 8)
        self.assertEqual(section_profile(both, faces, [2], depth=(-2, 2))[0]['width'], 4)
        self.assertEqual(section_profile(both, faces, [2], depth=(-6, -6))[0]['width'], 8)
        self.assertEqual(section_profile(both, faces[:1], [2])[0]['width'], 4)
        self.assertEqual(section_profile(both, [], [2])[0]['status'], 'MISSING')

    def test_one_sided_edit_preserves_opposite_edge(self):
        # At mid-height a change of +3 in the right base vertex shifts only
        # the right intersection by +1.5. The translated frame stays fixed.
        points = self.points + [19., 8., -11.]
        def read():
            return section_profile(points, self.faces, [10])[0]
        before = read()
        points[1, 0] += 3.
        after = read()
        self.assertEqual((after['left'], after['right']), (17., 22.5))
        self.assertEqual(after['width'] - before['width'], 1.5)
        self.assertEqual(after['left'], before['left'])
        points[1, 0] -= 3.
        self.assertEqual(read(), before)

    def test_coplanar_and_reordered_mesh(self):
        p = np.array([[0, 1, -1], [4, 1, -1], [4, 1, 1], [0, 1, 1], [2, 4, 2]])
        f = np.array([[0, 1, 2], [2, 3, 0], [3, 2, 4]])
        heights = [1., 1.01, 2.]
        a = section_profile(p, f, heights, depth=(-.5, .5))
        self.assertEqual((a[0]['left'], a[0]['right'], a[0]['left_z']), (0, 4, .5))
        self.assertEqual(a[1]['status'], 'MISSING')
        perm = [2, 4, 1, 3, 0]
        shuffled = np.argsort(perm)[f[::-1, ::-1]]
        self.assertEqual(section_profile(p, f, heights), section_profile(p[perm], shuffled, heights))

    def test_invalid(self):
        for faces in ([[1, 2, 3]], [[0, 1, 1]], [[0, 1.5, 2]], [[-1, 1, 2]], [[0, 1]]):
            with self.assertRaises(ValueError):
                section_profile(self.points, faces, [1])
        for depth in ((1, 0), (0, np.nan), (1,)):
            with self.assertRaises(ValueError):
                section_profile(self.points, self.faces, [1], depth=depth)
        with self.assertRaises(ValueError):
            section_profile(self.points, self.faces, [np.inf])


if __name__ == '__main__':
    unittest.main()
