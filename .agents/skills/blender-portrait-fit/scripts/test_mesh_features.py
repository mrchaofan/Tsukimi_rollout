"""Synthetic cages only. No Blender installation, image or model needed."""
import unittest

import numpy as np

from mesh_features import mesh_features, surface_path


class MeshFeatureTests(unittest.TestCase):
    def setUp(self):
        self.ring = np.array([[-2, -2, 0], [2, -2, 0], [2, 2, 0], [-2, 2, 0],
                              [-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], float)
        self.faces = [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)]

    def test_two_rims_no_artificial_diagonals(self):
        f = mesh_features(self.ring, self.faces)
        self.assertEqual(tuple(map(set, f['boundary_loops'])), ({0, 1, 2, 3}, {4, 5, 6, 7}))
        self.assertEqual(set(f['neighbors'][0]), {1, 3, 4})
        self.assertTrue(np.isnan(f['curvature']).all())
        self.assertFalse(f['nonmanifold'].any())
        np.testing.assert_allclose(f['normals'], np.tile([0, 0, 1], (8, 1)))

    def test_numbering_invariance_and_equal_path_tie(self):
        p = np.random.default_rng(736).permutation(len(self.ring))
        inv = np.argsort(p)
        a = mesh_features(self.ring, self.faces)
        b = mesh_features(self.ring[p], [inv[list(face)] for face in self.faces])
        for key in ('normals', 'edge_scale', 'curvature', 'boundary', 'nonmanifold'):
            np.testing.assert_allclose(a[key], b[key][inv])
        self.assertEqual(a['boundary_loops'], tuple(tuple(p[list(t)]) for t in b['boundary_loops']))
        for i in range(len(self.ring)):
            self.assertEqual(a['neighbors'][i], tuple(p[list(b['neighbors'][inv[i]])]))
        mask = np.arange(8) >= 4
        before = surface_path(self.ring, a['neighbors'], 4, 6, allowed=mask)
        after = surface_path(self.ring[p], b['neighbors'], inv[4], inv[6], allowed=mask[p])
        self.assertEqual(before, tuple(p[list(after)]))

    def test_sphere_sign_scale_and_reindex(self):
        verts = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], float)
        faces = np.array([[0, 1, 2], [0, 3, 1], [0, 2, 3], [1, 3, 2]])
        a = mesh_features(verts, faces)
        self.assertFalse(a['boundary'].any())
        np.testing.assert_allclose(a['curvature'], 1/np.sqrt(3))
        b = mesh_features(verts * 3, faces[:, ::-1])
        np.testing.assert_allclose(b['curvature'], -a['curvature']/3)
        verts[1, 1] += .24
        p = [1, 3, 0, 2]
        c = mesh_features(verts[p], np.argsort(p)[faces])
        np.testing.assert_allclose(c['curvature'], mesh_features(verts, faces)['curvature'][p])

    def test_branch_does_not_create_a_loop(self):
        points = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0]]
        f = mesh_features(points, [(0, 1, 2), (0, 3, 4)])
        self.assertTrue(f['nonmanifold'][0])
        self.assertEqual(f['boundary_loops'], ())
        f = mesh_features(points, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)])
        self.assertEqual(f['curvature'][0], 0.)

    def test_layer_boundary_and_density(self):
        # Two separate sheets with identical screen projections.
        a = np.vstack((self.ring[:4], self.ring[:4] + [0, 0, .001]))
        adj = mesh_features(a, [(0, 1, 2, 3), (4, 5, 6, 7)])['neighbors']
        mask = np.ones(8, bool)
        with self.assertRaises(ValueError):
            surface_path(a, adj, 0, 4, allowed=mask)
        self.assertEqual(surface_path(a, adj, 0, 2, allowed=mask, cost=[1,1,1,3,1,1,1,1]), (0,1,2))
        mask[1] = False
        self.assertEqual(surface_path(a, adj, 0, 2, allowed=mask), (0,3,2))
        mask[3] = False
        with self.assertRaises(ValueError):
            surface_path(a, adj, 0, 2, allowed=mask)
        with self.assertRaises(ValueError):
            surface_path(a, adj, 1, 2, allowed=mask)

    def test_invalid_inputs(self):
        for faces in ([], [(0, 1)], [(0, 2, -1)], [(0, 2, 2)], [(0, 1, 3)], [(0., 1, 2)]):
            with self.subTest(faces=faces), self.assertRaises(ValueError):
                mesh_features(self.ring[:3], faces)
        for z in (0, np.nan):
            with self.assertRaises(ValueError):
                mesh_features([(0, 0, z), (1, 0, 0), (2, 0, 0)], [(0, 1, 2)])
        with self.assertRaises(ValueError):
            mesh_features(self.ring[:4], [(0, 1, 2), (0, 3, 2)])


if __name__ == '__main__':
    unittest.main()
