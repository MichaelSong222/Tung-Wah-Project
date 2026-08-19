import os
import re
import cv2
import numpy as np


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DEFAULT_PARAMS_DIR = os.path.join(PROJECT_ROOT, 'camera_parameters')
FALLBACK_PARAMS_DIR = os.path.join(PROJECT_ROOT, 'calibration', 'camera_parameters')


def _numbers_from_file(path):
    text = open(path, 'r').read()
    return [float(x) for x in re.findall(
        r'[-+]?\d*\.\d+(?:[eE][-+]?\d+)?|[-+]?\d+(?:[eE][-+]?\d+)?', text)]


def _load_intrinsics(path):
    nums = _numbers_from_file(path)
    if len(nums) < 14:
        raise ValueError(f'Invalid intrinsics file: {path}')
    K = np.array(nums[:9],  dtype=float).reshape(3, 3)
    D = np.array(nums[9:],  dtype=float)
    return K, D


def _load_stereo(path):
    nums = _numbers_from_file(path)
    if len(nums) < 12:
        raise ValueError(f'Invalid stereo file: {path}')
    R = np.array(nums[:9],  dtype=float).reshape(3, 3)
    T = np.array(nums[9:12], dtype=float).reshape(3, 1)
    return R, T


def _load_rot_trans(path):
    nums = _numbers_from_file(path)
    if len(nums) < 12:
        raise ValueError(f'Invalid rot/trans file: {path}')
    R = np.array(nums[:9], dtype=float).reshape(3, 3)
    T = np.array(nums[9:12], dtype=float).reshape(3, 1)
    return R, T


class Triangulator:
    """
    双摄三角测量器。
    calibrated: bool — 是否已成功加载标定文件。
    未标定时所有方法返回 None，程序不会崩溃。
    """

    def __init__(self, params_dir: str = None):
        self.calibrated = False
        self.K0 = self.D0 = None
        self.K1 = self.D1 = None
        self.R0 = self.T0 = None
        self.R  = self.T  = None
        self.P0 = self.P1 = None
        self.params_dir = None
        self.loaded_files = {}

        candidate_dirs = [params_dir] if params_dir else [DEFAULT_PARAMS_DIR, FALLBACK_PARAMS_DIR]

        try:
            self._load_from_candidates(candidate_dirs)
            self.calibrated = True
            print('[Triangulator] Calibration loaded successfully.')
            print('[Triangulator] Real calibrated 3D triangulation enabled.')
        except Exception as e:
            print(f'[Triangulator] WARNING: {e}')
            print('[Triangulator] Missing calibration files:')
            print('  - camera0_intrinsics.dat or cam0_intrinsics.dat')
            print('  - camera1_intrinsics.dat or cam1_intrinsics.dat')
            print('  - camera1_rot_trans.dat or cam1_rot_trans.dat')
            print(f'  Place them in: {DEFAULT_PARAMS_DIR}')
            print(f'  Fallback directory also supported: {FALLBACK_PARAMS_DIR}')
            print('[Triangulator] Running in 2D fallback mode.')

    def _load_from_candidates(self, candidate_dirs):
        errors = []
        for params_dir in candidate_dirs:
            if not params_dir:
                continue
            params_dir = os.path.abspath(params_dir)
            print(f'[Triangulator] Checking calibration directory: {params_dir}')
            if not os.path.isdir(params_dir):
                errors.append(f'Directory does not exist: {params_dir}')
                continue
            try:
                self._load(params_dir)
                self.params_dir = params_dir
                print(f'[Triangulator] Using calibration directory: {params_dir}')
                return
            except Exception as e:
                errors.append(str(e))
        raise FileNotFoundError(' ; '.join(errors))

    def _find_file(self, params_dir, names):
        for name in names:
            path = os.path.join(params_dir, name)
            if os.path.isfile(path):
                return path
        return None

    def _intrinsics_names(self, cam_index):
        aliases = [f'cam{cam_index}', f'camera{cam_index}', str(cam_index)]
        exts = ['.dat', '.txt', '.yml', '.yaml']
        names = []
        for alias in aliases:
            for ext in exts:
                names.extend([
                    f'{alias}_intrinsics{ext}',
                    f'{alias}{ext}',
                    f'intrinsics_{alias}{ext}',
                ])
        return names

    def _rot_trans_names(self, cam_index):
        aliases = [f'cam{cam_index}', f'camera{cam_index}', str(cam_index)]
        exts = ['.dat', '.txt', '.yml', '.yaml']
        names = []
        for alias in aliases:
            for ext in exts:
                names.extend([
                    f'{alias}_rot_trans{ext}',
                    f'{alias}_extrinsics{ext}',
                    f'extrinsics_{alias}{ext}',
                    f'{alias}_stereo{ext}',
                ])
        return names

    def _load_intrinsics_for_camera(self, params_dir, cam_index):
        path = self._find_file(params_dir, self._intrinsics_names(cam_index))
        if path is None:
            raise FileNotFoundError(
                f'No intrinsics file for camera {cam_index} in {params_dir}')
        print(f'[Triangulator] Loaded intrinsics for camera {cam_index}: {path}')
        self.loaded_files[f'camera{cam_index}_intrinsics'] = path
        return _load_intrinsics(path)

    def _load_combined_stereo(self, params_dir):
        names = []
        for ext in ['.dat', '.txt', '.yml', '.yaml']:
            names.extend([
                f'stereo_params{ext}',
                f'stereo{ext}',
                f'extrinsics{ext}',
            ])
        path = self._find_file(params_dir, names)
        if path is None:
            return None
        R, T = _load_stereo(path)
        print(f'[Triangulator] Loaded stereo/extrinsics file: {path}')
        self.loaded_files['stereo_or_camera1_extrinsics'] = path
        return R, T

    def _load_camera_extrinsics(self, params_dir, cam_index):
        path = self._find_file(params_dir, self._rot_trans_names(cam_index))
        if path is None:
            raise FileNotFoundError(
                f'No extrinsics/rot_trans file for camera {cam_index} in {params_dir}')
        print(f'[Triangulator] Loaded extrinsics for camera {cam_index}: {path}')
        self.loaded_files[f'camera{cam_index}_extrinsics'] = path
        return _load_rot_trans(path)

    def _load(self, params_dir):
        self.K0, self.D0 = self._load_intrinsics_for_camera(params_dir, 0)
        self.K1, self.D1 = self._load_intrinsics_for_camera(params_dir, 1)

        combined = self._load_combined_stereo(params_dir)
        if combined is not None:
            self.R0 = np.eye(3, dtype=float)
            self.T0 = np.zeros((3, 1), dtype=float)
            self.R, self.T = combined
        else:
            self.R0, self.T0 = self._load_camera_extrinsics(params_dir, 0)
            self.R, self.T = self._load_camera_extrinsics(params_dir, 1)

        self.P0 = self.K0 @ np.hstack([self.R0, self.T0])
        self.P1 = self.K1 @ np.hstack([self.R, self.T])

    def triangulate_points(self, pts0, pts1):
        """三角测量 N 个点对，返回 (N, 3) 或 None（未标定时）。"""
        if not self.calibrated:
            return None
        pts0 = np.asarray(pts0, dtype=float)
        pts1 = np.asarray(pts1, dtype=float)
        if pts0.ndim == 1:
            pts0 = pts0.reshape(1, 2)
        if pts1.ndim == 1:
            pts1 = pts1.reshape(1, 2)
        pts4d = cv2.triangulatePoints(
            self.P0, self.P1,
            pts0.T.astype(float),
            pts1.T.astype(float)
        )
        pts3d = (pts4d[:3] / (pts4d[3] + 1e-9)).T
        return pts3d

    def triangulate_single(self, pt0, pt1):
        """三角测量单个点对，返回 (3,) 或 None（未标定时）。"""
        result = self.triangulate_points(
            np.array(pt0, dtype=float).reshape(1, 2),
            np.array(pt1, dtype=float).reshape(1, 2)
        )
        if result is None:
            return None
        return result[0]

    def reproject_point(self, point_3d, camera_index):
        """Project one calibrated 3D point back into a camera image."""
        if not self.calibrated:
            return None
        point = np.asarray(point_3d, dtype=float).reshape(-1)
        if point.shape[0] < 3 or not np.all(np.isfinite(point[:3])):
            return None
        projection = self.P0 if camera_index == 0 else self.P1 if camera_index == 1 else None
        if projection is None:
            raise ValueError(f'Unsupported camera index: {camera_index}')
        homogeneous = np.append(point[:3], 1.0)
        projected = projection @ homogeneous
        if not np.all(np.isfinite(projected)) or abs(projected[2]) < 1e-9:
            return None
        return projected[:2] / projected[2]

    def reprojection_error(self, point_3d, point_camera0, point_camera1):
        """Return the maximum two-camera reprojection error in pixels."""
        projected0 = self.reproject_point(point_3d, 0)
        projected1 = self.reproject_point(point_3d, 1)
        if projected0 is None or projected1 is None:
            return None
        observed0 = np.asarray(point_camera0, dtype=float).reshape(-1)
        observed1 = np.asarray(point_camera1, dtype=float).reshape(-1)
        if observed0.shape[0] < 2 or observed1.shape[0] < 2:
            return None
        errors = [
            np.linalg.norm(projected0 - observed0[:2]),
            np.linalg.norm(projected1 - observed1[:2]),
        ]
        if not np.all(np.isfinite(errors)):
            return None
        return float(max(errors))
