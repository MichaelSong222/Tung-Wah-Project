import os
import sys
import time

import cv2

try:
    import yaml
except ModuleNotFoundError:
    yaml = None


SETTINGS_FILE = 'calibration_settings.yaml'
PREVIEW_SECONDS = 2.0


def load_settings(path):
    with open(path, 'r') as f:
        if yaml is not None:
            return yaml.safe_load(f) or {}

        settings = {}
        for line in f:
            line = line.split('#', 1)[0].strip()
            if not line or ':' not in line:
                continue
            key, value = line.split(':', 1)
            value = value.strip()
            try:
                parsed = int(value)
            except ValueError:
                try:
                    parsed = float(value)
                except ValueError:
                    parsed = value
            settings[key.strip()] = parsed
        return settings


def as_int(settings, key, default=None):
    value = settings.get(key, default)
    if value is None:
        raise ValueError(f'Missing required setting: {key}')
    return int(value)


def open_camera(camera_index, target_width, target_height):
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        return cap, False, None, None

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, target_width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, target_height)
    time.sleep(0.2)

    ok = False
    frame = None
    for _ in range(10):
        ok, frame = cap.read()
        if ok and frame is not None:
            break
        time.sleep(0.05)

    if not ok or frame is None:
        return cap, False, None, None

    actual_height, actual_width = frame.shape[:2]
    return cap, True, frame, (actual_width, actual_height)


def draw_preview(frame, camera_index, target_size, actual_size, view_resize):
    display = frame.copy()
    lines = [
        f'Camera index: {camera_index}',
        f'Target: {target_size[0]} x {target_size[1]}',
        f'Actual: {actual_size[0]} x {actual_size[1]}',
        'Preview closes automatically. Press ESC or q to cancel.',
    ]
    y = 32
    for line in lines:
        cv2.putText(display, line, (20, y), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2, cv2.LINE_AA)
        y += 34

    if view_resize > 1:
        width = max(1, display.shape[1] // view_resize)
        height = max(1, display.shape[0] // view_resize)
        display = cv2.resize(display, (width, height), interpolation=cv2.INTER_AREA)
    return display


def print_camera_info(label, camera_index, target_size, ok, actual_size):
    print(f'[{label}] configured camera index: {camera_index}')
    print(f'[{label}] configured target resolution: {target_size[0]} x {target_size[1]}')
    print(f'[{label}] frame capture succeeded: {ok}')
    if actual_size is not None:
        print(f'[{label}] actual frame resolution: {actual_size[0]} x {actual_size[1]}')
    else:
        print(f'[{label}] actual frame resolution: unavailable')


def print_resolution_warning(target_size, actual0, actual1):
    print('')
    print('WARNING: Camera resolution mismatch detected.')
    print('')
    print('Configured target resolution:')
    print(f'{target_size[0]} x {target_size[1]}')
    print('')
    print('Actual resolution:')
    print(f'Camera 0: {actual0[0] if actual0 else "unavailable"} x {actual0[1] if actual0 else "unavailable"}')
    print(f'Camera 1: {actual1[0] if actual1 else "unavailable"} x {actual1[1] if actual1 else "unavailable"}')
    print('')
    print('Calibration will continue automatically.')
    print('')
    print('If this resolution is unintended, stop the program and manually update:')
    print('calibration/calibration_settings.yaml')
    print('')
    print('After changing frame_width or frame_height, rerun:')
    print('1_Camera_Calibration')


def show_preview(cap0, cap1, frame0, frame1, camera0, camera1, target_size, actual0, actual1, view_resize):
    print('')
    print(f'[Preflight] Preview windows are open for {PREVIEW_SECONDS:.0f} seconds.')
    print('[Preflight] Press ESC or q during preview to cancel calibration.')

    deadline = time.time() + PREVIEW_SECONDS
    while time.time() < deadline:
        preview0 = draw_preview(frame0, camera0, target_size, actual0, view_resize)
        preview1 = draw_preview(frame1, camera1, target_size, actual1, view_resize)
        cv2.imshow(f'Preflight Camera {camera0}', preview0)
        cv2.imshow(f'Preflight Camera {camera1}', preview1)

        key = cv2.waitKey(50) & 0xFF
        if key in (27, ord('q'), ord('Q')):
            print('[Preflight] User cancelled camera calibration preflight.')
            return False

        ok0, new_frame0 = cap0.read()
        ok1, new_frame1 = cap1.read()
        if ok0 and new_frame0 is not None:
            frame0 = new_frame0
        if ok1 and new_frame1 is not None:
            frame1 = new_frame1

    print('[Preflight] Camera check complete. Continuing calibration.')
    return True


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    settings_path = os.path.join(script_dir, SETTINGS_FILE)
    print('[Preflight] Checking camera access and configured frame size...')
    print(f'[Preflight] Reading settings: {settings_path}')

    try:
        settings = load_settings(settings_path)
        camera0 = as_int(settings, 'camera0')
        camera1 = as_int(settings, 'camera1')
        frame_width = as_int(settings, 'frame_width')
        frame_height = as_int(settings, 'frame_height')
        view_resize = max(1, as_int(settings, 'view_resize', 4))
    except Exception as exc:
        print(f'[Preflight] ERROR: Could not read calibration settings: {exc}')
        return 1

    target_size = (frame_width, frame_height)
    cap0 = cap1 = None
    try:
        cap0, ok0, frame0, actual0 = open_camera(camera0, frame_width, frame_height)
        cap1, ok1, frame1, actual1 = open_camera(camera1, frame_width, frame_height)

        print_camera_info('Camera 0', camera0, target_size, ok0, actual0)
        print_camera_info('Camera 1', camera1, target_size, ok1, actual1)

        if not ok0 or not ok1:
            print('')
            print('[Preflight] ERROR: One or both cameras could not open or capture frames.')
            print('Please check camera connections and camera permissions, then rerun 1_Camera_Calibration.')
            return 1

        resolution_mismatch = actual0 != target_size or actual1 != target_size
        if resolution_mismatch:
            print_resolution_warning(target_size, actual0, actual1)
        else:
            print('')
            print('[Preflight] Both cameras match the configured resolution.')

        if not show_preview(cap0, cap1, frame0, frame1, camera0, camera1, target_size, actual0, actual1, view_resize):
            return 1

        return 0
    finally:
        if cap0 is not None:
            cap0.release()
        if cap1 is not None:
            cap1.release()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    sys.exit(main())
