import numpy as np
from scipy.signal import butter, filtfilt


ANGLE_CLAMP = {
    'Flexion/Extension': (-95, 95),
    'Abduction/Adduction': (-40, 40),
    'Wrist_Flexion/Extension': (-85, 75),
    'Wrist_Radial/Ulnar_Deviation': (-35, 25),
}

HAND_SIGN_CONVENTION = {
    'Left': 1.0,
    'Right': 1.0,
}
FLEX_EXT_SIGN = {
    # Positive signed ROM is reported as flexion; negative is extension.
    'Right': {
        'Index': -1.0,
        'Middle': -1.0,
        'Ring': -1.0,
        'Pinky': -1.0,
    },
    'Left': {
        'Index': 1.0,
        'Middle': 1.0,
        'Ring': 1.0,
        'Pinky': 1.0,
    },
}
FLEXION_SIGN_CONVENTION = {
    'Left': 1.0,
    'Right': 1.0,
}
ABDUCTION_SIGN_CONVENTION = {
    # Matches the one-camera reference: positive = adduction, negative = abduction.
    'Left': -1.0,
    'Right': 1.0,
}
ROM_NEUTRAL_DEADBAND_DEGREES = 2.0
FINGER_FLEXION_SIGN_METHOD = {
    'Thumb': 'palm_cross',
    'Index': 'palm_cross',
    'Middle': 'palm_cross',
    'Ring': 'side_projection',
    'Pinky': 'side_projection',
}


def _normalize(vec):
    norm = np.linalg.norm(vec)
    if not np.isfinite(norm) or norm < 1e-6:
        return None
    return vec / norm


def project_vector(vector, plane_normal):
    normal = np.asarray(plane_normal, dtype=float)
    denom = float(np.dot(normal, normal))
    if not np.isfinite(denom) or denom < 1e-9:
        return np.asarray(vector, dtype=float)
    return np.asarray(vector, dtype=float) - (np.dot(vector, normal) / denom) * normal


def project_onto_plane(vector, plane_normal):
    normal_u = _normalize(np.asarray(plane_normal, dtype=float))
    if normal_u is None:
        return np.asarray(vector, dtype=float)
    return np.asarray(vector, dtype=float) - np.dot(vector, normal_u) * normal_u


def signed_angle_in_plane(ref_vec, cur_vec, plane_normal):
    normal_u = _normalize(np.asarray(plane_normal, dtype=float))
    ref_proj = _normalize(project_onto_plane(ref_vec, plane_normal))
    cur_proj = _normalize(project_onto_plane(cur_vec, plane_normal))
    if normal_u is None or ref_proj is None or cur_proj is None:
        return 0.0
    return float(np.degrees(np.arctan2(
        np.dot(np.cross(ref_proj, cur_proj), normal_u),
        np.dot(ref_proj, cur_proj),
    )))


def signed_angle(v_reference, v_motion, sign_normal, sign_flip=1.0):
    ref_u = _normalize(np.asarray(v_reference, dtype=float))
    mot_u = _normalize(np.asarray(v_motion, dtype=float))
    normal_u = _normalize(np.asarray(sign_normal, dtype=float))
    if ref_u is None or mot_u is None or normal_u is None:
        return 0.0
    dot = np.clip(np.dot(ref_u, mot_u), -1.0, 1.0)
    angle = np.degrees(np.arccos(dot))
    sign = np.sign(np.dot(np.cross(ref_u, mot_u), normal_u))
    if sign == 0:
        sign = 1.0
    return float(angle * sign * sign_flip)


class KinematicsEngine:
    def __init__(self, fps=30):
        self.fps = fps
        self.wrist_fe_buffer = {'Left': [], 'Right': []}
        self.wrist_ru_buffer = {'Left': [], 'Right': []}
        self.finger_buffers = {'Left': {}, 'Right': {}}

    def butter_lowpass_filter(self, data, cutoff=6.0, order=4):
        data = np.asarray(data, dtype=float)
        if len(data) <= order * 3:
            return data
        nyq = 0.5 * self.fps
        normal_cutoff = cutoff / nyq
        b, a = butter(order, normal_cutoff, btype='low', analog=False)
        return filtfilt(b, a, data)

    def calculate_angle_3d(self, p1, p2, p3):
        """
        Calculate a 3D joint angle from three 3D points.
        p2 is the joint center/vertex. Returns degrees.
        """
        p1 = np.asarray(p1, dtype=float)
        p2 = np.asarray(p2, dtype=float)
        p3 = np.asarray(p3, dtype=float)
        v1 = p1 - p2
        v2 = p3 - p2
        cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
        return float(np.degrees(np.arccos(np.clip(cos_angle, -1, 1))))

    def _signed_joint_angle(self, kpts_3d, p1_idx, p2_idx, p3_idx, normal, invert=False):
        v1 = kpts_3d[p1_idx] - kpts_3d[p2_idx]
        v2 = kpts_3d[p3_idx] - kpts_3d[p2_idx]
        angle = self.calculate_angle_3d(kpts_3d[p1_idx], kpts_3d[p2_idx], kpts_3d[p3_idx])
        rom = max(0.0, 180.0 - angle)
        sign = np.sign(np.dot(np.cross(v1, v2), normal))
        if sign == 0:
            sign = 1.0
        if invert:
            sign *= -1.0
        return float(rom * sign)

    def _flexion_direction_value(self, kpts_3d, ref_idx, vertex_idx, motion_idx, hand_label):
        """
        Old-reference side-plane sign logic, adapted so positive means flexion.
        The signed value is used only for direction; ROM magnitude remains
        180 - raw three-point joint angle.
        """
        n_side = kpts_3d[17] - kpts_3d[5]
        n_up = np.cross(kpts_3d[5] - kpts_3d[0], kpts_3d[17] - kpts_3d[0])
        if np.linalg.norm(n_side) < 1e-6 or np.linalg.norm(n_up) < 1e-6:
            return 0.0

        ref_vec = project_vector(kpts_3d[vertex_idx] - kpts_3d[ref_idx], n_side)
        motion_vec = project_vector(kpts_3d[motion_idx] - kpts_3d[vertex_idx], n_side)
        old_reference_angle = signed_angle(ref_vec, motion_vec, n_side)
        extension_axis = project_vector(n_up, n_side)
        if np.dot(motion_vec, extension_axis) < 0:
            old_reference_angle *= -1.0

        positive_flexion = -old_reference_angle
        return float(positive_flexion * FLEXION_SIGN_CONVENTION.get(hand_label, 1.0))

    def _signed_flexion_angle(
        self,
        kpts_3d,
        ref_idx,
        vertex_idx,
        motion_idx,
        hand_label,
        finger_name,
        palm_cross_normal=None,
        sign_method='side_projection',
    ):
        if finger_name in ('Index', 'Middle', 'Ring', 'Pinky') and palm_cross_normal is not None:
            ref_vec = kpts_3d[vertex_idx] - kpts_3d[ref_idx]
            cur_vec = kpts_3d[motion_idx] - kpts_3d[vertex_idx]
            signed_plane_angle = signed_angle_in_plane(ref_vec, cur_vec, palm_cross_normal)
            sign_multiplier = FLEX_EXT_SIGN.get(hand_label, {}).get(finger_name, 1.0)
            return float(signed_plane_angle * sign_multiplier)

        raw_angle = self.calculate_angle_3d(kpts_3d[ref_idx], kpts_3d[vertex_idx], kpts_3d[motion_idx])
        rom = max(0.0, 180.0 - raw_angle)
        if sign_method == 'palm_cross' and palm_cross_normal is not None:
            v1 = kpts_3d[ref_idx] - kpts_3d[vertex_idx]
            v2 = kpts_3d[motion_idx] - kpts_3d[vertex_idx]
            direction = float(np.dot(np.cross(v1, v2), palm_cross_normal))
        else:
            direction = self._flexion_direction_value(kpts_3d, ref_idx, vertex_idx, motion_idx, hand_label)
        sign = 1.0 if direction >= 0 else -1.0
        return float(rom * sign)

    def _signed_abduction_angle(self, kpts_3d, ref_idx, vertex_idx, motion_idx, hand_label):
        """
        Palm-plane finger abduction/adduction.
        Positive = adduction; negative = abduction. This intentionally differs
        from flexion/extension, which uses the three-point MCP bend magnitude.
        """
        palm_normal = np.cross(kpts_3d[5] - kpts_3d[0], kpts_3d[17] - kpts_3d[0])
        ref_vec = project_vector(kpts_3d[vertex_idx] - kpts_3d[ref_idx], palm_normal)
        motion_vec = project_vector(kpts_3d[motion_idx] - kpts_3d[vertex_idx], palm_normal)
        return float(signed_angle(
            ref_vec,
            motion_vec,
            palm_normal,
            sign_flip=ABDUCTION_SIGN_CONVENTION.get(hand_label, 1.0),
        ))

    def _palm_axes(self, kpts_3d):
        wrist = kpts_3d[0]
        index_mcp = kpts_3d[5]
        middle_mcp = kpts_3d[9]
        pinky_mcp = kpts_3d[17]

        palm_x = _normalize(pinky_mcp - index_mcp)
        palm_y = _normalize(middle_mcp - wrist)
        if palm_x is None or palm_y is None:
            return None

        palm_z = _normalize(np.cross(palm_x, palm_y))
        if palm_z is None:
            return None

        palm_y = _normalize(np.cross(palm_z, palm_x))
        if palm_y is None:
            return None

        return palm_x, palm_y, palm_z

    def _debug_joint_rom(self, kpts_3d, hand_label, finger_name, p1_idx, p2_idx, p3_idx, plane_normal):
        if hand_label != 'Right' or finger_name != 'Index':
            return
        count = getattr(self, '_debug_right_index_count', 0)
        if count >= 20:
            return
        v1 = kpts_3d[p1_idx] - kpts_3d[p2_idx]
        v2 = kpts_3d[p3_idx] - kpts_3d[p2_idx]
        raw_angle = self.calculate_angle_3d(kpts_3d[p1_idx], kpts_3d[p2_idx], kpts_3d[p3_idx])
        corrected_rom = max(0.0, 180.0 - raw_angle)
        ref_vec = kpts_3d[p2_idx] - kpts_3d[p1_idx]
        cur_vec = kpts_3d[p3_idx] - kpts_3d[p2_idx]
        direction = signed_angle_in_plane(ref_vec, cur_vec, plane_normal)
        signed_rom = direction * FLEX_EXT_SIGN.get(hand_label, {}).get(finger_name, 1.0)
        if abs(signed_rom) < ROM_NEUTRAL_DEADBAND_DEGREES:
            classified = 'Neutral'
        else:
            classified = 'Flexion' if signed_rom > 0 else 'Extension'
        print(
            '[KinematicsDebug] Right Index MCP '
            f'raw_angle={raw_angle:.4f}, rom_magnitude={corrected_rom:.4f}, '
            f'direction={direction:.6f}, signed_rom={signed_rom:.4f}, classified={classified}'
        )
        self._debug_right_index_count = count + 1

    def calculate_wrist_angles(self, kpts_3d, elbow_3d, hand_label='Right'):
        """
        Calculate wrist angles from a triangulated elbow and hand landmarks.

        The local hand axes use anatomical directions rather than image
        directions, so radial deviation has the same positive sign for both
        hands without an additional left-hand flip.

        Positive flexion/extension = flexion; negative = extension.
        Positive radial/ulnar = radial deviation; negative = ulnar deviation.
        """
        kpts_3d = np.asarray(kpts_3d, dtype=float)
        elbow_3d = np.asarray(elbow_3d, dtype=float).reshape(-1)
        if kpts_3d.shape != (21, 3) or elbow_3d.shape[0] < 3:
            return None
        required = np.vstack([kpts_3d[[0, 5, 9, 17]], elbow_3d[:3]])
        if not np.all(np.isfinite(required)):
            return None

        wrist = kpts_3d[0]
        forearm_axis = _normalize(wrist - elbow_3d[:3])
        hand_axis = _normalize(kpts_3d[9] - wrist)
        if forearm_axis is None or hand_axis is None:
            return None

        # Pinky-to-index points anatomically from ulnar to radial for either hand.
        radial_axis = _normalize(project_onto_plane(kpts_3d[5] - kpts_3d[17], hand_axis))
        if radial_axis is None:
            return None

        palm_normal = _normalize(np.cross(radial_axis, hand_axis))
        if palm_normal is None:
            return None
        if hand_label == 'Left':
            palm_normal *= -1.0

        longitudinal = float(np.dot(forearm_axis, hand_axis))
        fe_angle = -np.degrees(np.arctan2(
            float(np.dot(forearm_axis, palm_normal)),
            longitudinal,
        ))
        ru_angle = -np.degrees(np.arctan2(
            float(np.dot(forearm_axis, radial_axis)),
            longitudinal,
        ))

        return {
            'wrist_flexion_extension': float(fe_angle),
            'wrist_radial_ulnar': float(ru_angle),
        }

    def update_3d(self, kpts_3d, hand_label='Right', elbow_3d=None):
        """
        Return signed per-frame kinematics from real triangulated 3D landmarks.
        kpts_3d: shape (21, 3). If elbow_3d is unavailable, finger
        kinematics are returned but wrist keys are omitted (fail closed).
        """
        kpts_3d = np.asarray(kpts_3d, dtype=float)
        if kpts_3d.shape != (21, 3):
            return {}

        palm_axes = self._palm_axes(kpts_3d)
        if palm_axes is None:
            palm_x = np.array([1.0, 0.0, 0.0])
            palm_z = np.array([0.0, 0.0, 1.0])
        else:
            palm_x, _palm_y, palm_z = palm_axes

        hand_label = hand_label if hand_label in ('Left', 'Right') else 'Right'
        hand_sign_flip = HAND_SIGN_CONVENTION.get(hand_label, 1.0)
        angles = {}
        finger_specs = [
            ('Thumb', 1, 2),
            ('Index', 5, 6),
            ('Middle', 9, 10),
            ('Ring', 13, 14),
            ('Pinky', 17, 18),
        ]

        for finger_name, mcp_idx, pip_idx in finger_specs:
            flex_key = f'{hand_label}_{finger_name}_Flexion/Extension'
            abd_key = f'{hand_label}_{finger_name}_Abduction/Adduction'
            flex_axis = palm_x
            sign_method = FINGER_FLEXION_SIGN_METHOD.get(finger_name, 'palm_cross')
            self._debug_joint_rom(kpts_3d, hand_label, finger_name, 0, mcp_idx, pip_idx, flex_axis)
            angles[flex_key] = self._signed_flexion_angle(
                kpts_3d,
                0,
                mcp_idx,
                pip_idx,
                hand_label,
                finger_name,
                palm_cross_normal=flex_axis,
                sign_method=sign_method,
            )
            angles[abd_key] = self._signed_abduction_angle(
                kpts_3d, 0, mcp_idx, pip_idx, hand_label
            )
            self.finger_buffers[hand_label].setdefault(flex_key, []).append(angles[flex_key])
            self.finger_buffers[hand_label].setdefault(abd_key, []).append(angles[abd_key])

        wrist_angles = None
        if elbow_3d is not None:
            wrist_angles = self.calculate_wrist_angles(kpts_3d, elbow_3d, hand_label=hand_label)
        if wrist_angles is not None:
            self.wrist_fe_buffer[hand_label].append(wrist_angles['wrist_flexion_extension'])
            self.wrist_ru_buffer[hand_label].append(wrist_angles['wrist_radial_ulnar'])
            angles[f'{hand_label}_Wrist_Flexion/Extension'] = wrist_angles['wrist_flexion_extension']
            angles[f'{hand_label}_Wrist_Radial/Ulnar_Deviation'] = wrist_angles['wrist_radial_ulnar']
        return angles

    def _mean_velocity(self, values):
        values = np.asarray(values, dtype=float)
        if len(values) < 2:
            return 0.0
        return float(np.mean(np.abs(np.diff(values) * self.fps)))

    def _direction_stats(self, values, positive=True):
        values = np.asarray(values, dtype=float)
        if values.size == 0:
            return 0.0, 0.0, 0.0
        mask = values > 0 if positive else values < 0
        selected = np.abs(values[mask])
        if selected.size == 0:
            return 0.0, 0.0, 0.0
        velocity = np.abs(np.diff(values, prepend=values[0]) * self.fps)
        selected_velocity = velocity[mask]
        return (
            round(float(np.mean(selected)), 2),
            round(float(np.max(selected)), 2),
            round(float(np.mean(selected_velocity)), 2) if selected_velocity.size else 0.0,
        )

    def generate_report(self):
        rows = []
        for hand_label in ['Left', 'Right']:
            fe_vals = np.asarray(self.wrist_fe_buffer.get(hand_label, []), dtype=float)
            ru_vals = np.asarray(self.wrist_ru_buffer.get(hand_label, []), dtype=float)

            flex_mean, flex_max, flex_vel = self._direction_stats(fe_vals, positive=True)
            ext_mean, ext_max, ext_vel = self._direction_stats(fe_vals, positive=False)
            radial_mean, radial_max, radial_vel = self._direction_stats(ru_vals, positive=True)
            ulnar_mean, ulnar_max, ulnar_vel = self._direction_stats(ru_vals, positive=False)

            rows.extend([
                {
                    'Joint': f'{hand_label}_Wrist_Flexion',
                    'Mean ROM (deg)': flex_mean,
                    'Max ROM (deg)': flex_max,
                    'Mean Angular Velocity (deg/s)': flex_vel,
                },
                {
                    'Joint': f'{hand_label}_Wrist_Extension',
                    'Mean ROM (deg)': ext_mean,
                    'Max ROM (deg)': ext_max,
                    'Mean Angular Velocity (deg/s)': ext_vel,
                },
                {
                    'Joint': f'{hand_label}_Wrist_Radial_Deviation',
                    'Mean ROM (deg)': radial_mean,
                    'Max ROM (deg)': radial_max,
                    'Mean Angular Velocity (deg/s)': radial_vel,
                },
                {
                    'Joint': f'{hand_label}_Wrist_Ulnar_Deviation',
                    'Mean ROM (deg)': ulnar_mean,
                    'Max ROM (deg)': ulnar_max,
                    'Mean Angular Velocity (deg/s)': ulnar_vel,
                },
            ])
        return rows

    def process_trial_data(self, history_3d):
        result = {}
        for frame_pts in history_3d:
            result.update(self.update_3d(frame_pts))
        return result
