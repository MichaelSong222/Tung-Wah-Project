import sys
import os
import time
import cv2
import numpy as np
from datetime import datetime
from PyQt5.QtWidgets import QApplication, QFileDialog, QMessageBox, QShortcut
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QKeySequence

from camera_thread import CameraThread
from data_manager import DataManager
from kinematics_engine import KinematicsEngine
from pose_elbow import validated_pose_elbow_2d
from triangulation import Triangulator
from ui_mainwindow import UI_MainWindow


SYNC_TOLERANCE_MS = 50
MAX_ELBOW_REPROJECTION_ERROR_PX = 12.0


def format_trial_timer(seconds):
    minutes, secs = divmod(max(0, int(seconds)), 60)
    return f'Time: {minutes:02d}:{secs:02d}'


def display_handedness(label):
    return {'Left': 'Right', 'Right': 'Left'}.get(label, label)


def list_available_cameras():
    cameras = {}
    for i in range(8):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret and frame is not None:
                cameras[i] = f'Port {i}'
            cap.release()
    return cameras


def overlay_hand_guide(frame, overlay_image):
    """将手部引导图叠加到摄像头画面上，任何异常都安全返回原帧。"""
    # ✅ FIX1: 严格检查，overlay_image 无效时直接返回原帧，绝不覆盖
    if overlay_image is None:
        return frame
    if frame is None or not isinstance(frame, np.ndarray):
        return frame
    if not isinstance(overlay_image, np.ndarray):
        return frame
    try:
        h, w = frame.shape[:2]
        overlay_resized = cv2.resize(overlay_image, (w, h))
        if overlay_resized.ndim == 2:
            overlay_resized = cv2.cvtColor(overlay_resized, cv2.COLOR_GRAY2BGRA)
        elif overlay_resized.shape[2] == 3:
            overlay_resized = cv2.cvtColor(overlay_resized, cv2.COLOR_BGR2BGRA)
        b, g, r, a = cv2.split(overlay_resized)
        overlay_rgb = cv2.merge((b, g, r))
        mask     = cv2.medianBlur(a, 5)
        mask_inv = cv2.bitwise_not(mask)
        img1_bg  = cv2.bitwise_and(frame,       frame,       mask=mask_inv)
        img2_fg  = cv2.bitwise_and(overlay_rgb, overlay_rgb, mask=mask)
        return cv2.add(img1_bg, img2_fg)
    except Exception:
        return frame


class App(QApplication):
    def __init__(self, sys_argv):
        super().__init__(sys_argv)
        self.window = UI_MainWindow()

        self.is_calibrating    = False
        self.cameras_connected = False
        self.is_recording      = False
        self.trial_time        = 300
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_timer)
        self._hands3d_log_time = 0
        self._pose_elbow_log_time = 0
        self._fusion_debug_count = 0

        # ✅ FIX2: 加载手部引导图，失败时明确设为 None，不影响摄像头显示
        _assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')
        _img_path = os.path.join(_assets_dir, 'hand_outline.png')
        _img = cv2.imread(_img_path, cv2.IMREAD_UNCHANGED) if os.path.isfile(_img_path) else None
        if (
            _img is not None
            and _img.ndim == 3
            and _img.shape[2] == 4
            and np.any(_img[:, :, 3] < 255)
        ):
            self.hand_guide_img = _img
            print(f"[INFO] hand_outline.png loaded: {_img.shape}")
        else:
            self.hand_guide_img = None
            print(f"[WARN] hand_outline.png not found at {_img_path}, overlay disabled.")

        self.triangulator      = Triangulator()
        self.has_calibration   = bool(self.triangulator.calibrated)
        print(f'[State] triangulator.calibrated={self.triangulator.calibrated}')
        print('[PoseElbow] enabled two-camera MediaPipe Pose elbow reference')
        self.kinematics_engine = KinematicsEngine(fps=30)
        self.data_manager = None
        self.completed_data_manager = None

        self.available_cams = list_available_cameras()
        if not self.available_cams:
            QMessageBox.critical(self.window, 'Error', 'No cameras found! Please connect cameras and restart.')
            sys.exit()

        for port, name in self.available_cams.items():
            self.window.combo_cam0.addItem(name, port)
            self.window.combo_cam1.addItem(name, port)
        if self.window.combo_cam1.count() > 1:
            self.window.combo_cam1.setCurrentIndex(1)

        self.thread_cam0 = None
        self.thread_cam1 = None
        self.cam_buffer = {
            0: {'landmarks_2d': None, 'handedness': None, 'pose_arms': None, 'frame': None, 'ts': 0},
            1: {'landmarks_2d': None, 'handedness': None, 'pose_arms': None, 'frame': None, 'ts': 0},
        }
        self.latest_fused_landmarks = {}

        self.window.btn_connect.clicked.connect(self.toggle_camera_connection)
        self.window.btn_start.clicked.connect(self.start_trial)
        self.window.btn_stop.clicked.connect(self.stop_trial)
        self.window.btn_export.clicked.connect(self.export_report)
        self._setup_keyboard_shortcut()
        self._set_idle_controls()
        if self.has_calibration:
            self.window.lbl_status.setText(
                'Calibration loaded. Ready to start experiment after cameras connect.'
            )

        self.window.show()

    def _log_control_state(self):
        print(f'[State] triangulator.calibrated={self.triangulator.calibrated}')
        print(f'[State] cameras_connected={self.cameras_connected}')
        print(f'[State] recording={self.is_recording}')
        print(f'[State] Start Trial enabled={self.window.btn_start.isEnabled()}')

    def _set_idle_controls(self):
        self.window.btn_start.setEnabled(False)
        self.window.btn_stop.setEnabled(False)
        self.window.btn_export.setEnabled(self.completed_data_manager is not None and self.completed_data_manager.has_data())
        self._log_control_state()

    def _set_connected_controls(self):
        self.window.btn_start.setEnabled(bool(self.triangulator.calibrated))
        self.window.btn_stop.setEnabled(False)
        self.window.btn_export.setEnabled(self.completed_data_manager is not None and self.completed_data_manager.has_data())
        self._log_control_state()

    def _set_ready_controls(self):
        self.window.btn_start.setEnabled(bool(self.cameras_connected and self.triangulator.calibrated))
        self.window.btn_stop.setEnabled(False)
        self.window.btn_export.setEnabled(self.completed_data_manager is not None and self.completed_data_manager.has_data())
        self._log_control_state()

    def _set_recording_controls(self):
        self.window.btn_start.setEnabled(False)
        self.window.btn_stop.setEnabled(True)
        self.window.btn_export.setEnabled(False)
        self._log_control_state()

    # ------------------------------------------------------------------
    # Keyboard shortcut
    # ------------------------------------------------------------------
    def _setup_keyboard_shortcut(self):
        self.space_shortcut = QShortcut(QKeySequence(Qt.Key_Space), self.window)
        self.space_shortcut.setContext(Qt.ApplicationShortcut)
        self.space_shortcut.activated.connect(self.toggle_recording_shortcut)

    def toggle_recording_shortcut(self):
        if not self.cameras_connected:
            print('[Shortcut] Space ignored: cameras are not connected.')
            self.window.lbl_status.setText('Connect cameras before recording.')
            return
        if self.is_recording:
            self.stop_trial()
        else:
            self.start_trial()

    # ------------------------------------------------------------------
    # Camera connection
    # ------------------------------------------------------------------
    def toggle_camera_connection(self):
        if not self.cameras_connected:
            self.connect_cameras()
        else:
            self.disconnect_cameras()

    def connect_cameras(self):
        port0 = self.window.combo_cam0.currentData()
        port1 = self.window.combo_cam1.currentData()

        if port0 == port1:
            QMessageBox.warning(self.window, 'Warning', 'Both cameras are set to the same port!')
            return

        self.thread_cam0 = CameraThread(cam_id=0, port=port0)
        self.thread_cam1 = CameraThread(cam_id=1, port=port1)

        self.thread_cam0.frame_ready.connect(self.on_frame_ready)
        self.thread_cam1.frame_ready.connect(self.on_frame_ready)
        self.thread_cam0.error_signal.connect(self.on_camera_error)
        self.thread_cam1.error_signal.connect(self.on_camera_error)

        self.thread_cam0.start()
        self.thread_cam1.start()

        self.cameras_connected = True
        self.window.btn_connect.setText('Disconnect Cameras')
        self._set_connected_controls()
        if self.triangulator.calibrated:
            self.window.lbl_status.setText('Cameras connected. Calibration loaded. Ready to start experiment.')
        else:
            self.window.lbl_status.setText(
                'Cameras connected, but calibration parameters are missing. Please run calibration/calib.py first.'
            )

    def on_camera_error(self, cam_id, message):
        text = f'Camera {cam_id}: {message}'
        print(f'[CameraError] {text}')
        if self.cameras_connected:
            self.disconnect_cameras()
        self.window.lbl_status.setText(text)
        QMessageBox.critical(self.window, 'Camera Error', text)

    def disconnect_cameras(self):
        if self.thread_cam0:
            self.thread_cam0.stop()
            self.thread_cam0 = None
        if self.thread_cam1:
            self.thread_cam1.stop()
            self.thread_cam1 = None
        self.cameras_connected = False
        self.window.btn_connect.setText('Connect Cameras')
        self._set_idle_controls()
        if self.triangulator.calibrated:
            self.window.lbl_status.setText(
                'Cameras disconnected. Calibration loaded. Ready to start experiment after cameras connect.'
            )
        else:
            self.window.lbl_status.setText('Cameras disconnected.')

    # ------------------------------------------------------------------
    # Frame processing
    # ------------------------------------------------------------------
    def on_frame_ready(self, cam_id, frame, landmarks_2d, handedness, pose_arms):
        """每帧回调：更新缓冲区，显示画面，尝试融合。"""
        if frame is None or not isinstance(frame, np.ndarray):
            return

        self.cam_buffer[cam_id] = {
            'landmarks_2d': landmarks_2d,
            'handedness':   handedness,
            'pose_arms':    pose_arms,
            'frame':        frame,
            'ts':           time.time() * 1000,
        }

        # ✅ FIX4: 只有 hand_guide_img 不为 None 时才叠加，否则直接显示原帧
        display_frame = frame.copy()
        if self.hand_guide_img is not None:
            display_frame = overlay_hand_guide(display_frame, self.hand_guide_img)

        # 显示到 UI
        if cam_id == 0:
            self.window.update_camera_view(0, display_frame)
        else:
            self.window.update_camera_view(1, display_frame)

        # 尝试融合双摄数据
        self._try_fuse()

    def _try_fuse(self):
        """检查双摄缓冲区时间戳，若同步则融合处理。"""
        b0 = self.cam_buffer[0]
        b1 = self.cam_buffer[1]
        if b0['ts'] == 0 or b1['ts'] == 0:
            return
        if abs(b0['ts'] - b1['ts']) > SYNC_TOLERANCE_MS:
            return
        if b0['landmarks_2d'] is None or b1['landmarks_2d'] is None:
            if self.is_recording and self.data_manager is not None:
                self.data_manager.record_frame(datetime.now(), {}, {})
            return
        self.fuse_and_process(b0, b1)

    def fuse_and_process(self, b0, b1):
        """融合双摄 2D landmarks，三角测量得到 3D 坐标，计算运动学。"""
        lm0_list = b0['landmarks_2d']  # list of [label, pts_array]
        lm1_list = b1['landmarks_2d']  # list of [label, pts_array]
        h0_list  = b0['handedness']    # list of hand labels e.g. ['Left', 'Right']
        h1_list  = b1['handedness']

        if not lm0_list or not h0_list or not lm1_list or not h1_list:
            return

        # ✅ FIX5: landmarks_2d 是 list，正确转成 dict {hand_label: pts}
        # CameraThread 返回格式: landmarks_2d = list of np.ndarray, handedness = list of str
        # 对应关系: h0_list[i] -> lm0_list[i]
        lm0_dict = {}
        for i, raw_label in enumerate(h0_list):
            if i < len(lm0_list):
                label = display_handedness(raw_label)
                lm0_dict[label] = lm0_list[i]

        lm1_dict = {}
        for i, raw_label in enumerate(h1_list):
            if i < len(lm1_list):
                label = display_handedness(raw_label)
                lm1_dict[label] = lm1_list[i]

        fused_3d = {}
        elbows_3d = {}
        forearm_midpoints = {}

        for hand in ['Left', 'Right']:
            pts0 = lm0_dict.get(hand)
            pts1 = lm1_dict.get(hand)

            if pts0 is None or pts1 is None:
                continue

            pts0 = np.array(pts0, dtype=float)
            pts1 = np.array(pts1, dtype=float)

            if pts0.shape[0] != 21 or pts1.shape[0] != 21:
                continue

            # 三角测量
            kpts_3d = self.triangulator.triangulate_points(pts0, pts1)

            if kpts_3d is None:
                continue

            fused_3d[hand] = kpts_3d

            pose0 = (b0.get('pose_arms') or {}).get(hand)
            pose1 = (b1.get('pose_arms') or {}).get(hand)
            elbow0 = validated_pose_elbow_2d(pts0, pose0)
            elbow1 = validated_pose_elbow_2d(pts1, pose1)
            if elbow0 is not None and elbow1 is not None:
                elbow_3d = self.triangulator.triangulate_single(elbow0, elbow1)
                reprojection_error = self.triangulator.reprojection_error(
                    elbow_3d,
                    elbow0,
                    elbow1,
                ) if elbow_3d is not None else None
                if (
                    elbow_3d is not None
                    and np.all(np.isfinite(elbow_3d))
                    and reprojection_error is not None
                    and reprojection_error <= MAX_ELBOW_REPROJECTION_ERROR_PX
                ):
                    elbows_3d[hand] = np.asarray(elbow_3d, dtype=float)
                    forearm_midpoints[hand] = (
                        np.asarray(kpts_3d[0], dtype=float) + elbows_3d[hand]
                    ) / 2.0
            if self._fusion_debug_count < 5:
                print('[FusionDebug] source: fused two-camera triangulated 3D')
                print(f'[FusionDebug] camera0 landmark count: {len(lm0_list) if lm0_list else 0}')
                print(f'[FusionDebug] camera1 landmark count: {len(lm1_list) if lm1_list else 0}')
                print(f'[FusionDebug] matched hand label: {hand}')
                print(f'[FusionDebug] triangulated points: {len(kpts_3d)}')
                print(
                    f'[FusionDebug] {hand} P0={kpts_3d[0].tolist()} '
                    f'P5={kpts_3d[5].tolist()} P6={kpts_3d[6].tolist()}'
                )
                self._fusion_debug_count += 1

        if not fused_3d:
            return

        self.latest_fused_landmarks = fused_3d
        now = time.time()
        if now - self._hands3d_log_time > 2:
            left_count = len(fused_3d.get('Left', []))
            right_count = len(fused_3d.get('Right', []))
            print(f'[Hands3D] left points: {left_count}, right points: {right_count}')
            for raw_label in sorted(set((h0_list or []) + (h1_list or []))):
                mapped_label = display_handedness(raw_label)
                if mapped_label != raw_label:
                    print(f'[Hands3D] MediaPipe label {raw_label} mapped to display {mapped_label}')
            self._hands3d_log_time = now
        if now - self._pose_elbow_log_time > 3:
            for hand in ['Left', 'Right']:
                elbow = elbows_3d.get(hand)
                if elbow is not None:
                    print(
                        f'[PoseElbow] {hand.lower()} elbow triangulated: '
                        f'{elbow[0]:.4f} {elbow[1]:.4f} {elbow[2]:.4f}'
                    )
                else:
                    print(f'[PoseElbow] {hand.lower()} elbow unavailable; wrist angles omitted')
            self._pose_elbow_log_time = now

        # 更新 3D 渲染
        render_data = {
            hand: {
                'landmarks': points,
                'elbow': elbows_3d.get(hand),
                'forearm_midpoint': forearm_midpoints.get(hand),
            }
            for hand, points in fused_3d.items()
        }
        self.window.update_hands_3d(render_data)

        # 运动学计算（仅在 recording 时）
        if not self.is_recording or self.data_manager is None:
            return

        timestamp = datetime.now()
        frame_hands = {}
        kinematics = {}
        for hand in ['Left', 'Right']:
            kpts_3d = fused_3d.get(hand)
            if kpts_3d is None:
                continue

            elbow_3d = elbows_3d.get(hand)
            frame_hands[hand] = {
                'landmarks': np.asarray(kpts_3d, dtype=float),
                'elbow': elbow_3d,
                'forearm_midpoint': forearm_midpoints.get(hand),
            }
            angles = self.kinematics_engine.update_3d(
                kpts_3d,
                hand_label=hand,
                elbow_3d=elbow_3d,
            )
            kinematics.update(angles)
        self.data_manager.record_frame(timestamp, frame_hands, kinematics)

    # ------------------------------------------------------------------
    # Trial control
    # ------------------------------------------------------------------
    def start_trial(self):
        if not self.cameras_connected:
            QMessageBox.warning(self.window, 'Warning', 'Please connect cameras first.')
            return
        if not self.triangulator.calibrated:
            QMessageBox.warning(
                self.window,
                'Warning',
                'Calibration parameters are missing. Please run calibration/calib.py before experiment.',
            )
            self._set_connected_controls()
            return
        if self.completed_data_manager is not None and self.completed_data_manager.has_data():
            print('[State] Previous trial data cleared. New recording started.')
            self.window.lbl_status.setText('Previous trial data cleared. New recording started.')
        self.completed_data_manager = None
        self.data_manager = DataManager(
            fps=30,
            source_type='live fused two-camera 3D with MediaPipe Pose elbow reference',
        )
        self.is_recording  = True
        self.trial_time    = 300
        self.window.lbl_timer.setText(format_trial_timer(self.trial_time))
        self.timer.start(1000)
        self.window.lbl_status.setText('Experiment recording...')
        self._set_recording_controls()

    def stop_trial(self):
        if not self.is_recording:
            return
        self.is_recording = False
        self.timer.stop()
        if self.data_manager:
            self.completed_data_manager = self.data_manager
            self.data_manager = None
            self.window.lbl_status.setText('Experiment stopped. Data ready to export.')
        else:
            self.window.lbl_status.setText('Experiment stopped.')
        self._set_ready_controls()

    def export_report(self):
        if self.completed_data_manager is None or not self.completed_data_manager.has_data():
            QMessageBox.information(self.window, 'Export Report', 'No stopped experiment data is available to export.')
            return
        output_dir = QFileDialog.getExistingDirectory(self.window, 'Choose Export Folder')
        if not output_dir:
            return
        zip_path, zip_members = self.completed_data_manager.export(output_dir)
        self.window.lbl_status.setText(f'Export complete: {zip_path}')
        QMessageBox.information(
            self.window,
            'Export Complete',
            f'Trial report:\n{zip_path}\n\nFiles inside:\n' + '\n'.join(zip_members),
        )
        self._set_ready_controls()

    def update_timer(self):
        self.trial_time -= 1
        self.window.lbl_timer.setText(format_trial_timer(self.trial_time))
        if self.trial_time <= 0:
            self.stop_trial()

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------
    def cleanup(self):
        self.disconnect_cameras()


if __name__ == '__main__':
    app = App(sys.argv)
    exit_code = app.exec_()
    app.cleanup()
    sys.exit(exit_code)
