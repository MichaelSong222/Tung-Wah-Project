import csv
import os
import re
import tempfile
import zipfile
from datetime import datetime

import numpy as np

from kinematics_engine import (
    FLEXION_SIGN_CONVENTION,
    ROM_NEUTRAL_DEADBAND_DEGREES,
    project_vector,
    signed_angle,
)

ROM_NEUTRAL_DEADBAND_DEGREES = 2.0
MIN_SIGN_CROSSING_DT_SECONDS = 0.02
DEBUG_EXPORT = False


MOVEMENTS = [
    'Wrist Flexion',
    'Wrist Extension',
    'Wrist Radial Deviation',
    'Wrist Ulnar Deviation',
    'Thumb Finger Flexion',
    'Thumb Finger Extension',
    'Thumb Finger Adduction',
    'Thumb Finger Abduction',
    'Index Finger Flexion',
    'Index Finger Extension',
    'Index Finger Adduction',
    'Index Finger Abduction',
    'Middle Finger Flexion',
    'Middle Finger Extension',
    'Middle Finger Adduction',
    'Middle Finger Abduction',
    'Ring Finger Flexion',
    'Ring Finger Extension',
    'Ring Finger Adduction',
    'Ring Finger Abduction',
    'Pinky Finger Flexion',
    'Pinky Finger Extension',
    'Pinky Finger Adduction',
    'Pinky Finger Abduction',
]


KINEMATIC_KEY_BY_MOVEMENT = {
    'Wrist Flexion': ('Wrist_Flexion/Extension', 'positive'),
    'Wrist Extension': ('Wrist_Flexion/Extension', 'negative'),
    'Wrist Radial Deviation': ('Wrist_Radial/Ulnar_Deviation', 'positive'),
    'Wrist Ulnar Deviation': ('Wrist_Radial/Ulnar_Deviation', 'negative'),
}

for _finger in ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky']:
    KINEMATIC_KEY_BY_MOVEMENT[f'{_finger} Finger Flexion'] = (f'{_finger}_Flexion/Extension', 'positive')
    KINEMATIC_KEY_BY_MOVEMENT[f'{_finger} Finger Extension'] = (f'{_finger}_Flexion/Extension', 'negative')
    KINEMATIC_KEY_BY_MOVEMENT[f'{_finger} Finger Adduction'] = (f'{_finger}_Abduction/Adduction', 'positive')
    KINEMATIC_KEY_BY_MOVEMENT[f'{_finger} Finger Abduction'] = (f'{_finger}_Abduction/Adduction', 'negative')


class DataManager:
    def __init__(self, fps=30, source_type='fused two-camera triangulated 3D'):
        self.fps = fps
        self.source_type = source_type
        self.started_at = datetime.now()
        self.frames = []
        self.kinematics_history = []

    def clear(self):
        self.frames.clear()
        self.kinematics_history.clear()
        self.started_at = datetime.now()

    def has_data(self):
        return bool(self.frames)

    def record_frame(self, timestamp, hands, kinematics):
        self.frames.append({
            'timestamp': timestamp,
            'hands': hands,
        })
        self.kinematics_history.append({
            'timestamp': timestamp,
            'values': dict(kinematics or {}),
        })

    def _combined_columns(self):
        columns = ['Timestamp']
        for side in ['Right', 'Left']:
            for idx in range(21):
                for axis in ['X', 'Y', 'Z']:
                    columns.append(f'{side}_Point_{idx}_{axis}')
            for axis in ['X', 'Y', 'Z']:
                columns.append(f'{side}_Elbow_{axis}')
            for axis in ['X', 'Y', 'Z']:
                columns.append(f'{side}_Forearm_Midpoint_{axis}')
            # Backward-compatible alias. It now contains the real midpoint
            # derived from Pose elbow and hand wrist, never a virtual point.
            for axis in ['X', 'Y', 'Z']:
                columns.append(f'{side}_Forearm_Cutoff_{axis}')
        return columns

    def _point_values(self, point):
        if point is None:
            return ['', '', '']
        point = np.asarray(point, dtype=float).reshape(-1)
        if point.shape[0] < 3 or not np.all(np.isfinite(point[:3])):
            return ['', '', '']
        return [float(point[0]), float(point[1]), float(point[2])]

    def write_combined_points_csv(self, path):
        columns = self._combined_columns()
        with open(path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            for frame in self.frames:
                row = {'Timestamp': frame['timestamp'].isoformat()}
                hands = frame.get('hands', {})
                for side in ['Right', 'Left']:
                    hand_data = hands.get(side, {})
                    landmarks = hand_data.get('landmarks')
                    if landmarks is not None:
                        landmarks = np.asarray(landmarks, dtype=float)
                    for idx in range(21):
                        point = None
                        if landmarks is not None and landmarks.ndim == 2 and idx < len(landmarks):
                            point = landmarks[idx]
                        x, y, z = self._point_values(point)
                        row[f'{side}_Point_{idx}_X'] = x
                        row[f'{side}_Point_{idx}_Y'] = y
                        row[f'{side}_Point_{idx}_Z'] = z
                    x, y, z = self._point_values(hand_data.get('elbow'))
                    row[f'{side}_Elbow_X'] = x
                    row[f'{side}_Elbow_Y'] = y
                    row[f'{side}_Elbow_Z'] = z
                    x, y, z = self._point_values(hand_data.get('forearm_midpoint'))
                    row[f'{side}_Forearm_Midpoint_X'] = x
                    row[f'{side}_Forearm_Midpoint_Y'] = y
                    row[f'{side}_Forearm_Midpoint_Z'] = z
                    row[f'{side}_Forearm_Cutoff_X'] = x
                    row[f'{side}_Forearm_Cutoff_Y'] = y
                    row[f'{side}_Forearm_Cutoff_Z'] = z
                writer.writerow(row)

    def _series_for(self, side, movement):
        suffix, direction = KINEMATIC_KEY_BY_MOVEMENT[movement]
        key = f'{side}_{suffix}'
        timestamps = []
        values = []
        for entry in self.kinematics_history:
            value = entry.get('values', {}).get(key)
            if value is None:
                continue
            try:
                value = float(value)
            except (TypeError, ValueError):
                continue
            if np.isfinite(value):
                timestamps.append(entry.get('timestamp'))
                values.append(value)
        if not values:
            return [], np.array([], dtype=float), direction
        return timestamps, np.asarray(values, dtype=float), direction

    def _timestamp_seconds(self, timestamp):
        if hasattr(timestamp, 'timestamp'):
            return float(timestamp.timestamp())
        try:
            return float(datetime.fromisoformat(str(timestamp)).timestamp())
        except (TypeError, ValueError):
            return None

    def _valid_speeds(self, timestamps, values):
        speeds = []
        for idx in range(1, len(values)):
            t0 = self._timestamp_seconds(timestamps[idx - 1])
            t1 = self._timestamp_seconds(timestamps[idx])
            if t0 is None or t1 is None:
                continue
            dt = t1 - t0
            if dt <= 0 or dt < 0.005 or dt > 0.2:
                continue
            prev_value = float(values[idx - 1])
            curr_value = float(values[idx])
            if (
                prev_value * curr_value < 0
                and abs(prev_value) > ROM_NEUTRAL_DEADBAND_DEGREES
                and abs(curr_value) > ROM_NEUTRAL_DEADBAND_DEGREES
                and dt < MIN_SIGN_CROSSING_DT_SECONDS
            ):
                continue
            speeds.append(abs(curr_value - prev_value) / dt)
        return np.asarray(speeds, dtype=float)

    def _axis_series_for(self, side, suffix):
        key = f'{side}_{suffix}'
        timestamps = []
        values = []
        for entry in self.kinematics_history:
            value = entry.get('values', {}).get(key)
            if value is None:
                continue
            try:
                value = float(value)
            except (TypeError, ValueError):
                continue
            if np.isfinite(value):
                timestamps.append(entry.get('timestamp'))
                values.append(value)
        return timestamps, np.asarray(values, dtype=float)

    def _velocity_events_for_axis(self, axis_name, timestamps, values, limit=None):
        events = []
        for idx in range(1, len(values)):
            t0 = self._timestamp_seconds(timestamps[idx - 1])
            t1 = self._timestamp_seconds(timestamps[idx])
            if t0 is None or t1 is None:
                continue
            dt = t1 - t0
            if dt <= 0 or dt < 0.005 or dt > 0.2:
                continue
            angle_prev = float(values[idx - 1])
            angle_curr = float(values[idx])
            if (
                angle_prev * angle_curr < 0
                and abs(angle_prev) > ROM_NEUTRAL_DEADBAND_DEGREES
                and abs(angle_curr) > ROM_NEUTRAL_DEADBAND_DEGREES
                and dt < MIN_SIGN_CROSSING_DT_SECONDS
            ):
                continue
            delta = angle_curr - angle_prev
            speed = abs(delta) / dt
            events.append({
                'joint': axis_name,
                'timestamp_prev': timestamps[idx - 1],
                'timestamp_curr': timestamps[idx],
                'dt': dt,
                'angle_prev': angle_prev,
                'angle_curr': angle_curr,
                'delta_angle': delta,
                'speed': speed,
            })
        events.sort(key=lambda event: event['speed'], reverse=True)
        return events[:limit] if limit is not None else events

    def _all_velocity_events(self, limit=None):
        events = []
        for side in ['Right', 'Left']:
            axis_specs = [
                ('Wrist FlexExt Axis', 'Wrist_Flexion/Extension'),
                ('Wrist RadialUlnar Axis', 'Wrist_Radial/Ulnar_Deviation'),
            ]
            for finger in ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky']:
                axis_specs.extend([
                    (f'{finger} MCP FlexExt Axis', f'{finger}_Flexion/Extension'),
                    (f'{finger} MCP AbdAdd Axis', f'{finger}_Abduction/Adduction'),
                ])
            for axis_label, suffix in axis_specs:
                timestamps, values = self._axis_series_for(side, suffix)
                events.extend(self._velocity_events_for_axis(f'{side} {axis_label}', timestamps, values))
        events.sort(key=lambda event: event['speed'], reverse=True)
        return events[:limit] if limit is not None else events

    def _print_velocity_spikes(self):
        events = self._all_velocity_events(limit=10)
        if not events:
            print('[VelocityDebug] no valid velocity intervals found')
            return
        print('[VelocityDebug] top valid angular speed events:')
        for event in events:
            print(
                '[VelocityDebug] '
                f'joint={event["joint"]}, '
                f't_prev={event["timestamp_prev"]}, t_curr={event["timestamp_curr"]}, '
                f'dt={event["dt"]:.6f}, '
                f'angle_prev={event["angle_prev"]:.4f}, '
                f'angle_curr={event["angle_curr"]:.4f}, '
                f'delta={event["delta_angle"]:.4f}, '
                f'speed={event["speed"]:.4f}'
            )

    def _movement_stats(self, timestamps, values, direction):
        if values.size == 0:
            return 'N/A', 'N/A', 'N/A'
        if direction == 'positive':
            mask = values > ROM_NEUTRAL_DEADBAND_DEGREES
        else:
            mask = values < -ROM_NEUTRAL_DEADBAND_DEGREES
        selected = np.abs(values[mask])
        if selected.size == 0:
            return 0, 0, 0
        speeds = self._valid_speeds(timestamps, values)
        return (
            round(float(np.max(selected)), 4),
            round(float(np.mean(selected)), 4),
            round(float(np.mean(speeds)), 4) if speeds.size else 0,
        )

    def _debug_right_index_mcp(self):
        printed = 0
        for frame in self.frames:
            right = frame.get('hands', {}).get('Right')
            if not right:
                continue
            pts = right.get('landmarks')
            if pts is None:
                continue
            pts = np.asarray(pts, dtype=float)
            if pts.shape != (21, 3) or not np.all(np.isfinite(pts[[0, 5, 6, 9, 17]])):
                continue

            v1 = pts[0] - pts[5]
            v2 = pts[6] - pts[5]
            denom = np.linalg.norm(v1) * np.linalg.norm(v2)
            if denom < 1e-6:
                continue
            raw_angle = float(np.degrees(np.arccos(np.clip(np.dot(v1, v2) / denom, -1.0, 1.0))))
            rom_magnitude = max(0.0, 180.0 - raw_angle)
            palm_x = pts[17] - pts[5]
            palm_y = pts[9] - pts[0]
            palm_x_norm = np.linalg.norm(palm_x)
            palm_y_norm = np.linalg.norm(palm_y)
            if palm_x_norm < 1e-6 or palm_y_norm < 1e-6:
                continue
            palm_x = palm_x / palm_x_norm
            palm_y = palm_y / palm_y_norm
            palm_z = np.cross(palm_x, palm_y)
            palm_z_norm = np.linalg.norm(palm_z)
            if palm_z_norm < 1e-6:
                continue
            palm_z = palm_z / palm_z_norm
            direction = float(np.dot(np.cross(v1, v2), palm_z))
            signed_rom = rom_magnitude * (1.0 if direction >= 0 else -1.0)
            if abs(signed_rom) < ROM_NEUTRAL_DEADBAND_DEGREES:
                classification = 'neutral'
            else:
                classification = 'flexion' if signed_rom > 0 else 'extension'
            print(
                '[ProcessingDebug] '
                f'timestamp={frame.get("timestamp")}, source={self.source_type}, '
                f'P0={pts[0].tolist()}, P5={pts[5].tolist()}, P6={pts[6].tolist()}, '
                f'raw_angle={raw_angle:.4f}, rom_magnitude={rom_magnitude:.4f}, '
                f'direction={direction:.6f}, signed_rom={signed_rom:.4f}, classified={classification}'
            )
            printed += 1
            if printed >= 20:
                return

    def _finger_flexion_direction(self, pts, ref_idx, vertex_idx, motion_idx, side):
        n_side = pts[17] - pts[5]
        n_up = np.cross(pts[5] - pts[0], pts[17] - pts[0])
        if np.linalg.norm(n_side) < 1e-6 or np.linalg.norm(n_up) < 1e-6:
            return 0.0
        ref_vec = project_vector(pts[vertex_idx] - pts[ref_idx], n_side)
        motion_vec = project_vector(pts[motion_idx] - pts[vertex_idx], n_side)
        old_reference_angle = signed_angle(ref_vec, motion_vec, n_side)
        extension_axis = project_vector(n_up, n_side)
        if np.dot(motion_vec, extension_axis) < 0:
            old_reference_angle *= -1.0
        return float(-old_reference_angle * FLEXION_SIGN_CONVENTION.get(side, 1.0))

    def write_processed_result_csv(self, path):
        valid_right = sum(1 for frame in self.frames if 'Right' in frame.get('hands', {}))
        valid_left = sum(1 for frame in self.frames if 'Left' in frame.get('hands', {}))
        print(f'[Processing] Processing source: {self.source_type}')
        print(f'[Processing] fused 3D frame count: {len(self.frames)}')
        print(f'[Processing] valid right-hand frames: {valid_right}')
        print(f'[Processing] valid left-hand frames: {valid_left}')
        if DEBUG_EXPORT:
            self._debug_right_index_mcp()
            self._print_velocity_spikes()
        with open(path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['Side', 'Movement', 'MAX ROM', 'Average ROM', 'Angular speed'])
            writer.writeheader()
            for side in ['Right', 'Left']:
                for movement in MOVEMENTS:
                    timestamps, values, direction = self._series_for(side, movement)
                    max_rom, avg_rom, angular_speed = self._movement_stats(timestamps, values, direction)
                    writer.writerow({
                        'Side': side,
                        'Movement': movement,
                        'MAX ROM': max_rom,
                        'Average ROM': avg_rom,
                        'Angular speed': angular_speed,
                    })

    def export(self, output_dir, base_name=None):
        os.makedirs(output_dir, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        if base_name:
            safe_base = os.path.splitext(os.path.basename(base_name))[0]
            zip_name = f'{safe_base}.zip'
            match = re.search(r'(\d{8}_\d{6})$', safe_base)
            file_ts = match.group(1) if match else ts
        else:
            safe_base = f'trial_report_{ts}'
            zip_name = f'{safe_base}.zip'
            file_ts = ts

        zip_path = os.path.join(output_dir, zip_name)
        processed_name = f'processed_result_{file_ts}.csv'
        combined_name = f'combined_3d_points_{file_ts}.csv'
        members = [processed_name, combined_name]

        with tempfile.TemporaryDirectory() as tmp_dir:
            processed_path = os.path.join(tmp_dir, processed_name)
            combined_path = os.path.join(tmp_dir, combined_name)
            self.write_processed_result_csv(processed_path)
            self.write_combined_points_csv(combined_path)

            debug_paths = []
            if DEBUG_EXPORT:
                debug_paths = list(self.write_debug_csvs(tmp_dir))
                members.extend(os.path.basename(path) for path in debug_paths)

            with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                zf.write(processed_path, arcname=processed_name)
                zf.write(combined_path, arcname=combined_name)
                for debug_path in debug_paths:
                    zf.write(debug_path, arcname=os.path.basename(debug_path))

        print(f'[Export] DEBUG_EXPORT={DEBUG_EXPORT}')
        print(f'[Export] wrote trial report zip: {zip_path}')
        print(f'[Export] zip members: {members}')
        return zip_path, members

    def write_debug_csvs(self, output_dir):
        os.makedirs(output_dir, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        source_path = os.path.join(output_dir, f'debug_data_source_{ts}.csv')
        index_path = os.path.join(output_dir, f'debug_right_index_mcp_{ts}.csv')
        velocity_path = os.path.join(output_dir, f'debug_velocity_spikes_{ts}.csv')

        point_columns = []
        for side in ['right', 'left']:
            for idx in [0, 5, 6]:
                for axis in ['x', 'y', 'z']:
                    point_columns.append(f'{side}_p{idx}_{axis}')

        with open(source_path, 'w', newline='') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=['timestamp', 'source_type', 'right_valid', 'left_valid'] + point_columns,
            )
            writer.writeheader()
            for frame in self.frames:
                hands = frame.get('hands', {})
                row = {
                    'timestamp': frame.get('timestamp'),
                    'source_type': self.source_type,
                    'right_valid': 'Right' in hands,
                    'left_valid': 'Left' in hands,
                }
                for side_name, side_key in [('right', 'Right'), ('left', 'Left')]:
                    pts = hands.get(side_key, {}).get('landmarks')
                    pts = np.asarray(pts, dtype=float) if pts is not None else None
                    for idx in [0, 5, 6]:
                        values = ['', '', '']
                        if pts is not None and pts.shape == (21, 3) and np.all(np.isfinite(pts[idx])):
                            values = [float(pts[idx, 0]), float(pts[idx, 1]), float(pts[idx, 2])]
                        row[f'{side_name}_p{idx}_x'] = values[0]
                        row[f'{side_name}_p{idx}_y'] = values[1]
                        row[f'{side_name}_p{idx}_z'] = values[2]
                writer.writerow(row)

        with open(index_path, 'w', newline='') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=['timestamp', 'raw_angle', 'rom_magnitude', 'direction', 'signed_rom', 'classification'],
            )
            writer.writeheader()
            for frame in self.frames:
                right = frame.get('hands', {}).get('Right')
                if not right:
                    continue
                pts = right.get('landmarks')
                if pts is None:
                    continue
                pts = np.asarray(pts, dtype=float)
                if pts.shape != (21, 3) or not np.all(np.isfinite(pts[[0, 5, 6, 9, 17]])):
                    continue
                v1 = pts[0] - pts[5]
                v2 = pts[6] - pts[5]
                denom = np.linalg.norm(v1) * np.linalg.norm(v2)
                if denom < 1e-6:
                    continue
                raw_angle = float(np.degrees(np.arccos(np.clip(np.dot(v1, v2) / denom, -1.0, 1.0))))
                rom_magnitude = max(0.0, 180.0 - raw_angle)
                palm_x = pts[17] - pts[5]
                palm_y = pts[9] - pts[0]
                palm_x_norm = np.linalg.norm(palm_x)
                palm_y_norm = np.linalg.norm(palm_y)
                if palm_x_norm < 1e-6 or palm_y_norm < 1e-6:
                    continue
                palm_x = palm_x / palm_x_norm
                palm_y = palm_y / palm_y_norm
                palm_z = np.cross(palm_x, palm_y)
                palm_z_norm = np.linalg.norm(palm_z)
                if palm_z_norm < 1e-6:
                    continue
                palm_z = palm_z / palm_z_norm
                direction = float(np.dot(np.cross(v1, v2), palm_z))
                signed_rom = rom_magnitude * (1.0 if direction >= 0 else -1.0)
                if abs(signed_rom) < ROM_NEUTRAL_DEADBAND_DEGREES:
                    classification = 'neutral'
                else:
                    classification = 'flexion' if signed_rom > 0 else 'extension'
                writer.writerow({
                    'timestamp': frame.get('timestamp'),
                    'raw_angle': raw_angle,
                    'rom_magnitude': rom_magnitude,
                    'direction': direction,
                    'signed_rom': signed_rom,
                    'classification': classification,
                })

        with open(velocity_path, 'w', newline='') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    'joint',
                    'timestamp_prev',
                    'timestamp_curr',
                    'dt',
                    'angle_prev',
                    'angle_curr',
                    'delta_angle',
                    'speed',
                ],
            )
            writer.writeheader()
            for event in self._all_velocity_events(limit=100):
                writer.writerow(event)

        print(f'[DebugExport] wrote data source debug: {source_path}')
        print(f'[DebugExport] wrote Right Index MCP debug: {index_path}')
        print(f'[DebugExport] wrote velocity spike debug: {velocity_path}')
        return source_path, index_path, velocity_path
