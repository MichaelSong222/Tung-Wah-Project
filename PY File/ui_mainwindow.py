import cv2
import numpy as np
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401


thumb_f = [[0, 1], [1, 2], [2, 3], [3, 4]]
index_f = [[0, 5], [5, 6], [6, 7], [7, 8]]
middle_f = [[0, 9], [9, 10], [10, 11], [11, 12]]
ring_f = [[0, 13], [13, 14], [14, 15], [15, 16]]
pinkie_f = [[0, 17], [17, 18], [18, 19], [19, 20]]

fingers = [pinkie_f, ring_f, middle_f, index_f, thumb_f]
finger_colors = ['red', 'blue', 'green', 'black', 'orange']

Rz = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
Rx = np.array([[1., 0., 0.], [0., -1., 0.], [0., 0., -1.]])


def rotate_kpts(kpts_3d):
    return np.array([Rz @ Rx @ kpt for kpt in kpts_3d], dtype=float)


class UI_MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Two-Camera 3D Hand Kinematics Analysis System')
        self.resize(1320, 900)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        cam_select_layout = QHBoxLayout()
        self.combo_cam0 = QComboBox()
        self.combo_cam1 = QComboBox()
        self.combo_cam_left = self.combo_cam0
        self.combo_cam_right = self.combo_cam1
        self.btn_connect = QPushButton('Connect Cameras')

        cam_select_layout.addWidget(QLabel('Camera 0:'))
        cam_select_layout.addWidget(self.combo_cam0)
        cam_select_layout.addWidget(QLabel('Camera 1:'))
        cam_select_layout.addWidget(self.combo_cam1)
        cam_select_layout.addWidget(self.btn_connect)
        main_layout.addLayout(cam_select_layout)

        control_layout = QHBoxLayout()
        self.btn_calibrate = QPushButton('Start Calibration')
        self.btn_calibrate.hide()
        self.btn_start = QPushButton('Start Trial')
        self.btn_stop = QPushButton('Stop Trial')
        self.btn_export = QPushButton('Export Report')
        for btn in (self.btn_start, self.btn_stop, self.btn_export):
            btn.setFocusPolicy(Qt.NoFocus)
        self.trial_control_widgets = [self.btn_start, self.btn_stop, self.btn_export]
        for btn in self.trial_control_widgets:
            btn.setEnabled(False)

        self.lbl_timer = QLabel('Time: 05:00')
        self.lbl_timer.setStyleSheet('font-size: 24px; font-weight: bold; color: red;')
        self.lbl_shortcuts = QLabel('Shortcut: Space = Start/Stop Recording')
        self.lbl_shortcuts.setStyleSheet('font-size: 13px; color: #444444;')
        self.lbl_status = QLabel('Status: Please select camera ports and connect.')
        self.lbl_status.setStyleSheet('font-size: 15px; font-weight: bold;')
        self.aruco_indicator = QLabel('MediaPipe Pose elbow reference')
        self.aruco_indicator.setStyleSheet('color: #555555; font-weight: bold;')
        self.aruco_indicator.hide()

        control_layout.addWidget(self.btn_start)
        control_layout.addWidget(self.btn_stop)
        control_layout.addWidget(self.btn_export)
        control_layout.addWidget(self.lbl_timer)
        control_layout.addWidget(self.lbl_shortcuts)
        control_layout.addWidget(self.lbl_status, stretch=1)
        main_layout.addLayout(control_layout)

        camera_layout = QHBoxLayout()
        self.lbl_cam0 = QLabel('Camera 0 Preview (No Signal)')
        self.lbl_cam1 = QLabel('Camera 1 Preview (No Signal)')
        self.lbl_cam_left = self.lbl_cam0
        self.lbl_cam_right = self.lbl_cam1
        for label in (self.lbl_cam0, self.lbl_cam1):
            label.setStyleSheet('background-color: black; color: white; font-size: 18px;')
            label.setAlignment(Qt.AlignCenter)
            label.setFixedSize(640, 300)
            camera_layout.addWidget(label)
        main_layout.addLayout(camera_layout)

        view_layout = QHBoxLayout()
        left_box = QVBoxLayout()
        right_box = QVBoxLayout()

        lbl_left_3d = QLabel('Left Hand 3D')
        lbl_right_3d = QLabel('Right Hand 3D')
        for lbl in (lbl_left_3d, lbl_right_3d):
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet('font-size: 15px; font-weight: bold;')

        self.fig_left = plt.figure(figsize=(4, 4))
        self.ax_left = self.fig_left.add_subplot(111, projection='3d')
        self.canvas_left = FigureCanvasQTAgg(self.fig_left)

        self.fig_right = plt.figure(figsize=(4, 4))
        self.ax_right = self.fig_right.add_subplot(111, projection='3d')
        self.canvas_right = FigureCanvasQTAgg(self.fig_right)

        left_box.addWidget(lbl_left_3d)
        left_box.addWidget(self.canvas_left)
        right_box.addWidget(lbl_right_3d)
        right_box.addWidget(self.canvas_right)
        view_layout.addLayout(left_box)
        view_layout.addLayout(right_box)
        main_layout.addLayout(view_layout, stretch=1)

        self._init_3d_axis(self.ax_left, 'Left Hand')
        self._init_3d_axis(self.ax_right, 'Right Hand')
        self.canvas_left.draw()
        self.canvas_right.draw()

    def _frame_to_pixmap(self, frame):
        rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        qimage = QImage(rgb_image.data, w, h, ch * w, QImage.Format_RGB888)
        return QPixmap.fromImage(qimage)

    def update_camera_view(self, cam_id, frame):
        pixmap = self._frame_to_pixmap(frame)
        label = self.lbl_cam0 if cam_id == 0 else self.lbl_cam1
        label.setPixmap(pixmap.scaled(label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def update_aruco_indicator(self, detected):
        self.aruco_indicator.setText('MediaPipe Pose elbow reference')
        self.aruco_indicator.setStyleSheet('color: #555555; font-weight: bold;')

    def _init_3d_axis(self, ax, title):
        ax.cla()
        ax.set_title(title)
        ax.plot([0, 5], [0, 0], [0, 0], linewidth=2, color='red')
        ax.plot([0, 0], [0, 5], [0, 0], linewidth=2, color='blue')
        ax.plot([0, 0], [0, 0], [0, 5], linewidth=2, color='black')
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_zticks([])
        ax.set_xlim3d(-7, 8)
        ax.set_xlabel('x')
        ax.set_ylim3d(-7, 8)
        ax.set_ylabel('y')
        ax.set_zlim3d(0, 15)
        ax.set_zlabel('z')
        ax.set_facecolor('white')

    def _autoscale_3d_axis(self, ax, kpts_3d):
        pts = np.asarray(kpts_3d, dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 3:
            return

        valid = np.all(np.isfinite(pts), axis=1)
        pts = pts[valid]
        if len(pts) == 0:
            return

        mins = pts.min(axis=0)
        maxs = pts.max(axis=0)
        center = (mins + maxs) / 2.0
        span = maxs - mins
        radius = max(float(np.max(span)) / 2.0, 1e-3)
        radius *= 1.4

        ax.set_xlim(center[0] - radius, center[0] + radius)
        ax.set_ylim(center[1] - radius, center[1] + radius)
        ax.set_zlim(center[2] - radius, center[2] + radius)
        try:
            ax.set_box_aspect((1, 1, 1))
        except Exception:
            pass

    def update_3d_view(
        self,
        ax,
        canvas,
        kpts_3d,
        title,
        elbow=None,
        forearm_midpoint=None,
    ):
        ax.cla()
        if isinstance(kpts_3d, dict):
            elbow = kpts_3d.get('elbow')
            forearm_midpoint = kpts_3d.get('forearm_midpoint')
            kpts_3d = kpts_3d.get('landmarks')

        raw_kpts = np.asarray(kpts_3d, dtype=float)
        kpts = raw_kpts.copy()
        if kpts.shape != (21, 3):
            self._init_3d_axis(ax, title)
            canvas.draw()
            return

        kpts = kpts - kpts[0]
        kpts = rotate_kpts(kpts)
        elbow_plot = None
        if elbow is not None:
            elbow_array = np.asarray(elbow, dtype=float).reshape(-1)
            if (
                elbow_array.shape[0] >= 3
                and np.all(np.isfinite(elbow_array[:3]))
                and np.all(np.isfinite(raw_kpts[0]))
            ):
                elbow_plot = rotate_kpts(
                    np.asarray([elbow_array[:3] - raw_kpts[0]], dtype=float)
                )[0]

        midpoint_plot = None
        if forearm_midpoint is not None:
            midpoint = np.asarray(forearm_midpoint, dtype=float).reshape(-1)
            if (
                midpoint.shape[0] >= 3
                and np.all(np.isfinite(midpoint[:3]))
                and np.all(np.isfinite(raw_kpts[0]))
            ):
                midpoint_plot = rotate_kpts(
                    np.asarray([midpoint[:3] - raw_kpts[0]], dtype=float)
                )[0]

        for finger, color in zip(fingers, finger_colors):
            for seg in finger:
                if not np.all(np.isfinite(kpts[seg])):
                    continue
                ax.plot(
                    [kpts[seg[0], 0], kpts[seg[1], 0]],
                    [kpts[seg[0], 1], kpts[seg[1], 1]],
                    [kpts[seg[0], 2], kpts[seg[1], 2]],
                    linewidth=4,
                    c=color,
                )

        if elbow_plot is not None and np.all(np.isfinite(kpts[0])):
            ax.plot(
                [kpts[0, 0], elbow_plot[0]],
                [kpts[0, 1], elbow_plot[1]],
                [kpts[0, 2], elbow_plot[2]],
                linewidth=3,
                c='purple',
            )
            ax.scatter(
                [elbow_plot[0]],
                [elbow_plot[1]],
                [elbow_plot[2]],
                s=55,
                c='purple',
                marker='o',
                label='Pose elbow',
            )
        if midpoint_plot is not None:
            ax.scatter(
                [midpoint_plot[0]],
                [midpoint_plot[1]],
                [midpoint_plot[2]],
                s=40,
                c='orange',
                marker='o',
                label='Forearm midpoint',
            )

        ax.plot([0, 5], [0, 0], [0, 0], linewidth=2, color='red')
        ax.plot([0, 0], [0, 5], [0, 0], linewidth=2, color='blue')
        ax.plot([0, 0], [0, 0], [0, 5], linewidth=2, color='black')
        ax.set_title(title)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_zticks([])
        ax.set_xlabel('x')
        ax.set_ylabel('y')
        ax.set_zlabel('z')
        ax.set_facecolor('white')
        autoscale_pts = kpts
        if elbow_plot is not None:
            autoscale_pts = np.vstack([autoscale_pts, elbow_plot.reshape(1, 3)])
        if midpoint_plot is not None:
            autoscale_pts = np.vstack([autoscale_pts, midpoint_plot.reshape(1, 3)])
        self._autoscale_3d_axis(ax, autoscale_pts)
        canvas.draw()

    def update_hands_3d(self, landmarks_by_hand):
        self._3d_frame_counter = getattr(self, '_3d_frame_counter', 0) + 1
        if self._3d_frame_counter % 3 != 0:
            return
        if 'Left' in landmarks_by_hand:
            self.update_3d_view(self.ax_left, self.canvas_left, landmarks_by_hand['Left'], 'Left Hand')
        if 'Right' in landmarks_by_hand:
            self.update_3d_view(self.ax_right, self.canvas_right, landmarks_by_hand['Right'], 'Right Hand')

    def update_hand_3d(self, hand_label, kpts_3d):
        self.update_hands_3d({hand_label: kpts_3d})
