import cv2
import threading
import queue
import time

class CameraStream:
    def __init__(self, src=0, name="Camera"):
        self.src = src
        self.cap = cv2.VideoCapture(src)

        # Handle Mac webcam resolutions
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        self.q = queue.Queue(maxsize=2)
        self.stopped = False
        self.name = name

    def start(self):
        # Fallback if camera index doesn't exist (e.g., only 1 webcam on Mac)
        if not self.cap.isOpened():
            print(f"[WARN] Camera {self.src} not found! Falling back to Camera 0 to prevent crash.")
            self.cap = cv2.VideoCapture(0)

        t = threading.Thread(target=self.update, args=())
        t.daemon = True
        t.start()
        time.sleep(1.0) # Warmup time for camera sensors
        return self

    def update(self):
        while not self.stopped:
            if not self.q.full():
                ret, frame = self.cap.read()
                if not ret:
                    self.stop()
                    return
                self.q.put(frame)
            else:
                time.sleep(0.005) # Prevent CPU pegging

    def read(self):
        return self.q.get() if not self.q.empty() else None

    def stop(self):
        self.stopped = True
        if self.cap.isOpened():
            self.cap.release()
