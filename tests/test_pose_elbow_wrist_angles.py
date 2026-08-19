import csv
import os
import sys
import tempfile
import unittest
from datetime import datetime

import numpy as np


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PY_DIR = os.path.join(PROJECT_ROOT, 'PY File')
if PY_DIR not in sys.path:
    sys.path.insert(0, PY_DIR)

from data_manager import DataManager
from camera_thread import load_calibrated_capture_resolution
from kinematics_engine import KinematicsEngine
from pose_elbow import validated_pose_elbow_2d
from triangulation import Triangulator


def rotation_z(angle_degrees):
    angle = np.deg2rad(angle_degrees)
    return np.array([
        [np.cos(angle), -np.sin(angle), 0.0],
        [np.sin(angle), np.cos(angle), 0.0],
        [0.0, 0.0, 1.0],
    ])


def deviation_hand(side, movement, angle_degrees=15.0):
    points = np.zeros((21, 3), dtype=float)
    if side == 'Right':
        base = {
            5: np.array([-0.5, 1.0, 0.0]),
            9: np.array([0.0, 1.0, 0.0]),
            17: np.array([0.5, 1.0, 0.0]),
        }
        signed_rotation = angle_degrees if movement == 'radial' else -angle_degrees
    else:
        base = {
            5: np.array([0.5, 1.0, 0.0]),
            9: np.array([0.0, 1.0, 0.0]),
            17: np.array([-0.5, 1.0, 0.0]),
        }
        signed_rotation = -angle_degrees if movement == 'radial' else angle_degrees
    rotation = rotation_z(signed_rotation)
    for index, point in base.items():
        points[index] = rotation @ point
    return points


def flexion_hand(side, movement, angle_degrees=15.0):
    points = np.zeros((21, 3), dtype=float)
    angle = np.deg2rad(angle_degrees)
    z_sign = -1.0 if movement == 'flexion' else 1.0
    hand_axis = np.array([0.0, np.cos(angle), z_sign * np.sin(angle)])
    radial_offset = np.array([-0.5, 0.0, 0.0]) if side == 'Right' else np.array([0.5, 0.0, 0.0])
    points[9] = hand_axis
    points[5] = hand_axis + radial_offset
    points[17] = hand_axis - radial_offset
    return points


class WristAngleConventionTests(unittest.TestCase):
    def setUp(self):
        self.engine = KinematicsEngine(fps=30)
        self.elbow = np.array([0.0, -1.0, 0.0])

    def test_radial_is_positive_and_ulnar_negative_for_both_hands(self):
        for side in ('Right', 'Left'):
            with self.subTest(side=side, movement='radial'):
                result = self.engine.calculate_wrist_angles(
                    deviation_hand(side, 'radial'), self.elbow, side
                )
                self.assertAlmostEqual(result['wrist_radial_ulnar'], 15.0, places=6)
            with self.subTest(side=side, movement='ulnar'):
                result = self.engine.calculate_wrist_angles(
                    deviation_hand(side, 'ulnar'), self.elbow, side
                )
                self.assertAlmostEqual(result['wrist_radial_ulnar'], -15.0, places=6)

    def test_flexion_is_positive_and_extension_negative_for_both_hands(self):
        for side in ('Right', 'Left'):
            with self.subTest(side=side, movement='flexion'):
                result = self.engine.calculate_wrist_angles(
                    flexion_hand(side, 'flexion'), self.elbow, side
                )
                self.assertAlmostEqual(result['wrist_flexion_extension'], 15.0, places=6)
            with self.subTest(side=side, movement='extension'):
                result = self.engine.calculate_wrist_angles(
                    flexion_hand(side, 'extension'), self.elbow, side
                )
                self.assertAlmostEqual(result['wrist_flexion_extension'], -15.0, places=6)

    def test_missing_elbow_omits_wrist_outputs_instead_of_writing_zero(self):
        self.engine._debug_right_index_count = 20
        result = self.engine.update_3d(deviation_hand('Right', 'radial'), 'Right')
        self.assertNotIn('Right_Wrist_Flexion/Extension', result)
        self.assertNotIn('Right_Wrist_Radial/Ulnar_Deviation', result)


class PoseElbowQualityControlTests(unittest.TestCase):
    def setUp(self):
        self.hand = np.zeros((21, 2), dtype=float)
        self.hand[0] = [100.0, 100.0]
        self.hand[5] = [80.0, 70.0]
        self.hand[17] = [120.0, 70.0]
        self.valid_arm = {
            'elbow': np.array([100.0, 220.0]),
            'wrist': np.array([105.0, 102.0]),
            'elbow_visibility': 0.9,
            'wrist_visibility': 0.9,
            'frame_width': 640,
            'frame_height': 480,
        }

    def test_valid_pose_elbow_is_accepted(self):
        result = validated_pose_elbow_2d(self.hand, self.valid_arm)
        np.testing.assert_allclose(result, [100.0, 220.0])

    def test_low_visibility_is_rejected(self):
        arm = dict(self.valid_arm, elbow_visibility=0.2)
        self.assertIsNone(validated_pose_elbow_2d(self.hand, arm))

    def test_wrong_pose_wrist_association_is_rejected(self):
        arm = dict(self.valid_arm, wrist=np.array([500.0, 400.0]))
        self.assertIsNone(validated_pose_elbow_2d(self.hand, arm))

    def test_out_of_frame_elbow_is_rejected(self):
        arm = dict(self.valid_arm, elbow=np.array([-10.0, 220.0]))
        self.assertIsNone(validated_pose_elbow_2d(self.hand, arm))


class ExportSchemaTests(unittest.TestCase):
    def test_combined_export_contains_real_elbow_and_midpoint_columns(self):
        manager = DataManager()
        manager.record_frame(
            datetime(2026, 8, 19),
            {
                'Right': {
                    'landmarks': np.zeros((21, 3)),
                    'elbow': np.array([1.0, 2.0, 3.0]),
                    'forearm_midpoint': np.array([0.5, 1.0, 1.5]),
                }
            },
            {},
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, 'combined.csv')
            manager.write_combined_points_csv(path)
            with open(path, newline='') as stream:
                row = next(csv.DictReader(stream))
        self.assertEqual(row['Right_Elbow_X'], '1.0')
        self.assertEqual(row['Right_Forearm_Midpoint_Z'], '1.5')
        self.assertEqual(row['Right_Forearm_Cutoff_Z'], '1.5')


class ElbowTriangulationTests(unittest.TestCase):
    def test_elbow_triangulation_and_reprojection_qc(self):
        triangulator = Triangulator.__new__(Triangulator)
        triangulator.calibrated = True
        triangulator.P0 = np.array([
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
        ])
        triangulator.P1 = np.array([
            [1.0, 0.0, 0.0, -0.2],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
        ])
        expected = np.array([0.2, 0.1, 2.0])
        observed0 = triangulator.reproject_point(expected, 0)
        observed1 = triangulator.reproject_point(expected, 1)
        reconstructed = triangulator.triangulate_single(observed0, observed1)
        np.testing.assert_allclose(reconstructed, expected, atol=1e-6)
        self.assertLess(
            triangulator.reprojection_error(reconstructed, observed0, observed1),
            1e-6,
        )


class CaptureConfigurationTests(unittest.TestCase):
    def test_live_capture_resolution_matches_calibration_settings(self):
        self.assertEqual(load_calibrated_capture_resolution(), (1920, 1080))


if __name__ == '__main__':
    unittest.main()
