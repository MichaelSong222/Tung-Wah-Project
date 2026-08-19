import cv2
import math
import time
import numpy as np


def find_available_cameras(max_index=10):
    available = []

    print("Scanning for cameras...")

    for index in range(max_index):
        cap = cv2.VideoCapture(index)

        if cap.isOpened():
            ret, frame = cap.read()

            if ret and frame is not None:
                print(f"Camera found at index {index}")
                available.append(index)
            else:
                print(f"Camera {index} opened but no frame received.")

            cap.release()
        else:
            print(f"No camera at index {index}")

        time.sleep(0.1)

    return available


def normalize_frame(frame, width=480, height=360):
    """
    Make sure every frame has the same size and color format.
    This prevents hconcat/vconcat errors.
    """

    if frame is None:
        return np.zeros((height, width, 3), dtype=np.uint8)

    # If grayscale, convert to BGR
    if len(frame.shape) == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)

    # If image has alpha channel, convert BGRA to BGR
    if len(frame.shape) == 3 and frame.shape[2] == 4:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

    # Resize to fixed size
    frame = cv2.resize(frame, (width, height))

    # Make sure type is uint8
    if frame.dtype != np.uint8:
        frame = frame.astype(np.uint8)

    return frame


def create_camera_grid(frames, frame_width=480, frame_height=360):
    """
    Combine all camera frames into a grid.
    """

    if len(frames) == 0:
        return None

    num_frames = len(frames)
    cols = math.ceil(math.sqrt(num_frames))
    rows = math.ceil(num_frames / cols)

    resized_frames = []

    for frame in frames:
        fixed_frame = normalize_frame(frame, frame_width, frame_height)
        resized_frames.append(fixed_frame)

    # Create blank frame with the correct size and type
    blank = np.zeros((frame_height, frame_width, 3), dtype=np.uint8)

    # Add blank frames if needed to complete the grid
    while len(resized_frames) < rows * cols:
        resized_frames.append(blank.copy())

    grid_rows = []

    for r in range(rows):
        row_frames = resized_frames[r * cols:(r + 1) * cols]
        row = cv2.hconcat(row_frames)
        grid_rows.append(row)

    grid = cv2.vconcat(grid_rows)
    return grid


def main():
    max_camera_index = 10

    camera_indexes = find_available_cameras(max_index=max_camera_index)

    if len(camera_indexes) == 0:
        print("No cameras found.")
        return

    print("\nAvailable cameras:")
    print(camera_indexes)

    caps = []

    for index in camera_indexes:
        cap = cv2.VideoCapture(index)

        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

            caps.append((index, cap))
            print(f"Opened camera {index}")
        else:
            print(f"Could not open camera {index}")

    print("\nShowing all detected cameras.")
    print("Press q to quit.")

    while True:
        frames = []

        for index, cap in caps:
            ret, frame = cap.read()

            if not ret or frame is None:
                frame = np.zeros((360, 480, 3), dtype=np.uint8)

                cv2.putText(
                    frame,
                    f"Camera {index}: No Signal",
                    (30, 180),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 0, 255),
                    2
                )
            else:
                cv2.putText(
                    frame,
                    f"Camera Index: {index}",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (0, 255, 0),
                    2
                )

            frames.append(frame)

        grid = create_camera_grid(frames)

        if grid is None:
            print("No frames received.")
            break

        cv2.imshow("All Camera Views", grid)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    for index, cap in caps:
        cap.release()

    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
