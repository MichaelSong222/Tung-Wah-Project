import numpy as np


POSE_VISIBILITY_THRESHOLD = 0.5
POSE_HAND_WRIST_DISTANCE_SCALE = 3.0
POSE_HAND_WRIST_MIN_DISTANCE_PX = 40.0


def validated_pose_elbow_2d(hand_points_2d, pose_arm):
    """Return a Pose elbow only when visibility and wrist association pass QC."""
    points = np.asarray(hand_points_2d, dtype=float)
    if points.shape != (21, 2) or not np.all(np.isfinite(points[[0, 5, 17]])):
        return None
    if not isinstance(pose_arm, dict):
        return None

    elbow = np.asarray(pose_arm.get('elbow'), dtype=float).reshape(-1)
    pose_wrist = np.asarray(pose_arm.get('wrist'), dtype=float).reshape(-1)
    if elbow.shape[0] < 2 or pose_wrist.shape[0] < 2:
        return None
    if not np.all(np.isfinite(elbow[:2])) or not np.all(np.isfinite(pose_wrist[:2])):
        return None
    if float(pose_arm.get('elbow_visibility', 0.0)) < POSE_VISIBILITY_THRESHOLD:
        return None
    if float(pose_arm.get('wrist_visibility', 0.0)) < POSE_VISIBILITY_THRESHOLD:
        return None
    frame_width = float(pose_arm.get('frame_width', 0.0))
    frame_height = float(pose_arm.get('frame_height', 0.0))
    if frame_width <= 0 or frame_height <= 0:
        return None
    if not (0 <= elbow[0] < frame_width and 0 <= elbow[1] < frame_height):
        return None
    if not (0 <= pose_wrist[0] < frame_width and 0 <= pose_wrist[1] < frame_height):
        return None

    palm_width = float(np.linalg.norm(points[5] - points[17]))
    max_distance = max(
        POSE_HAND_WRIST_MIN_DISTANCE_PX,
        POSE_HAND_WRIST_DISTANCE_SCALE * palm_width,
    )
    if np.linalg.norm(points[0] - pose_wrist[:2]) > max_distance:
        return None
    return elbow[:2].copy()
