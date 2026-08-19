import os
import re

import cv2
import mediapipe as mp
import numpy as np
from PyQt5.QtCore import QThread, pyqtSignal


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CALIBRATION_SETTINGS_PATH = os.path.join(
    PROJECT_ROOT,
    'calibration',
    'calibration_settings.yaml',
)


def load_calibrated_capture_resolution(path=CALIBRATION_SETTINGS_PATH):
    with open(path, 'r') as stream:
        text = stream.read()

    def integer_setting(name):
        match = re.search(rf'^\s*{re.escape(name)}\s*:\s*(\d+)\s*$', text, re.MULTILINE)
        return int(match.group(1)) if match else 0

    width = integer_setting('frame_width')
    height = integer_setting('frame_height')
    if width <= 0 or height <= 0:
        raise ValueError(f'Invalid frame resolution in {path}')
    return width, height


class CameraThread(QThread):
    # landmarks_2d: list of np.ndarray(21,2) | handedness: list of str
    # pose_arms: {'Left'/'Right': {'elbow', 'wrist', visibility fields}}
    frame_ready  = pyqtSignal(int, np.ndarray, object, object, object)
    error_signal = pyqtSignal(int, str)

    def __init__(self, cam_id, port, parent=None):
        super().__init__(parent)
        self.cam_id   = cam_id
        self.port     = port
        self._running = False
        self.frame_width, self.frame_height = load_calibrated_capture_resolution()
        self.mp_hands = mp.solutions.hands
        self.hands    = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=0,
            smooth_landmarks=True,
            enable_segmentation=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

    def _pose_arms_2d(self, pose_landmarks, frame_width, frame_height):
        if pose_landmarks is None:
            return {}

        landmarks = pose_landmarks.landmark
        result = {}
        for side in ('Left', 'Right'):
            elbow_idx = getattr(self.mp_pose.PoseLandmark, f'{side.upper()}_ELBOW').value
            wrist_idx = getattr(self.mp_pose.PoseLandmark, f'{side.upper()}_WRIST').value
            elbow = landmarks[elbow_idx]
            wrist = landmarks[wrist_idx]
            result[side] = {
                'elbow': np.array(
                    [elbow.x * frame_width, elbow.y * frame_height], dtype=float
                ),
                'wrist': np.array(
                    [wrist.x * frame_width, wrist.y * frame_height], dtype=float
                ),
                'elbow_visibility': float(elbow.visibility),
                'wrist_visibility': float(wrist.visibility),
                'frame_width': int(frame_width),
                'frame_height': int(frame_height),
            }
        return result

    def _draw_pose_arms(self, frame, pose_arms):
        colors = {'Left': (0, 165, 255), 'Right': (255, 255, 0)}
        for side, arm in (pose_arms or {}).items():
            if min(
                float(arm.get('elbow_visibility', 0.0)),
                float(arm.get('wrist_visibility', 0.0)),
            ) < 0.5:
                continue
            elbow = np.asarray(arm.get('elbow'), dtype=float)
            wrist = np.asarray(arm.get('wrist'), dtype=float)
            if elbow.shape != (2,) or wrist.shape != (2,):
                continue
            if not np.all(np.isfinite(elbow)) or not np.all(np.isfinite(wrist)):
                continue
            color = colors.get(side, (255, 255, 255))
            elbow_xy = tuple(np.rint(elbow).astype(int))
            wrist_xy = tuple(np.rint(wrist).astype(int))
            cv2.line(frame, elbow_xy, wrist_xy, color, 3, cv2.LINE_AA)
            cv2.circle(frame, elbow_xy, 8, color, -1, cv2.LINE_AA)
            cv2.putText(
                frame,
                f'{side} elbow',
                (elbow_xy[0] + 10, elbow_xy[1] - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                color,
                2,
                cv2.LINE_AA,
            )

    def run(self):
        self._running = True
        cap = cv2.VideoCapture(self.port)
        if not cap.isOpened():
            self.error_signal.emit(self.cam_id, f"Cannot open camera port {self.port}")
            self.hands.close()
            self.pose.close()
            return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
        resolution_checked = False

        while self._running:
            ret, frame = cap.read()
            if not ret or frame is None:
                continue
            if not resolution_checked:
                actual_height, actual_width = frame.shape[:2]
                if (actual_width, actual_height) != (self.frame_width, self.frame_height):
                    self.error_signal.emit(
                        self.cam_id,
                        'Camera resolution does not match calibration: '
                        f'expected {self.frame_width}x{self.frame_height}, '
                        f'got {actual_width}x{actual_height}. Reconfigure or recalibrate.',
                    )
                    break
                resolution_checked = True

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            hand_results = self.hands.process(rgb)

            # Pose only needs the upper-limb geometry, so a smaller inference
            # image substantially reduces the two-camera real-time workload.
            pose_rgb = cv2.resize(rgb, (640, 360), interpolation=cv2.INTER_AREA)
            pose_results = self.pose.process(pose_rgb)

            landmarks_2d = []
            handedness   = []

            if hand_results.multi_hand_landmarks and hand_results.multi_handedness:
                h, w = frame.shape[:2]
                for hand_lm, hand_info in zip(
                    hand_results.multi_hand_landmarks,
                    hand_results.multi_handedness
                ):
                    label = hand_info.classification[0].label  # 'Left' or 'Right'
                    pts   = np.array(
                        [[lm.x * w, lm.y * h] for lm in hand_lm.landmark],
                        dtype=float
                    )  # shape (21, 2)
                    landmarks_2d.append(pts)
                    handedness.append(label)
                    mp.solutions.drawing_utils.draw_landmarks(
                        frame, hand_lm, self.mp_hands.HAND_CONNECTIONS
                    )

            h, w = frame.shape[:2]
            pose_arms = self._pose_arms_2d(
                pose_results.pose_landmarks if pose_results else None,
                w,
                h,
            )
            self._draw_pose_arms(frame, pose_arms)

            self.frame_ready.emit(
                self.cam_id,
                frame,
                landmarks_2d if landmarks_2d else None,
                handedness   if handedness   else None,
                pose_arms if pose_arms else None,
            )

        cap.release()
        self.hands.close()
        self.pose.close()

    def stop(self):
        self._running = False
        self.wait(2000)
