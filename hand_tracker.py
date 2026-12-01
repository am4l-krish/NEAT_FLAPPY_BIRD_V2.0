import os
import threading
import time
from settings import *


try:
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision
    CAMERA_AVAILABLE = True
except ImportError:
    CAMERA_AVAILABLE = False
    print("[WARNING] mediapipe / opencv not found. Running keyboard-only mode.")
    print("          Install with: pip install mediapipe opencv-python")

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "hand_landmarker.task")

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

# ─────────────────────────── HAND TRACKER ────────────────────────────────────
class HandTracker:
    """
    Background thread: reads webcam + runs MediaPipe HandLandmarker.
    Stores a small RGB preview (bytes) that the pygame main thread draws.
    """

    FINGER_TIPS = [8, 12, 16, 20]
    FINGER_PIPS = [6, 10, 14, 18]

    def __init__(self):
        self.flap_triggered = False
        self.running        = False
        self.camera_ok      = False
        self.fingers_up     = 0
        self.palm_open      = False
        self._was_open      = False
        self._lock          = threading.Lock()
        self._last_flap_t   = 0
        self._thread        = None
        self._cap           = None
        self._preview       = None   # RGB bytes, PREV_W x PREV_H

    def start(self):
        if not CAMERA_AVAILABLE:
            return

        if not os.path.exists(MODEL_PATH):
            print("[WARNING] hand_landmarker.task not found next to game.py.")
            print("          Keyboard-only mode. See the setup note at the top of this file.")
            return

        for idx in range(3):
            cap = cv2.VideoCapture(idx)
            if cap.isOpened():
                self._cap = cap
                break
            cap.release()

        if self._cap is None:
            print("[WARNING] No webcam found. Using keyboard-only mode.")
            return

        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAM_W)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        for _ in range(5):          # warm up
            self._cap.read()

        self.camera_ok = True
        self.running   = True
        self._thread   = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        print("[INFO] Hand tracker started — open your palm to flap!")

    def stop(self):
        self.running = False
        if self._cap:
            self._cap.release()

    def consume_flap(self):
        with self._lock:
            if self.flap_triggered:
                self.flap_triggered = False
                return True
            return False

    def get_status(self):
        with self._lock:
            return self.fingers_up, self.palm_open

    def get_preview(self):
        with self._lock:
            return self._preview

    def _loop(self):
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        landmarker = vision.HandLandmarker.create_from_options(options)
        t0 = time.time()

        while self.running:
            ret, frame = self._cap.read()
            if not ret:
                time.sleep(0.03)
                continue

            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = landmarker.detect_for_video(mp_image, int((time.time() - t0) * 1000))

            fingers_up = 0
            palm_open = False

            if result.hand_landmarks:
                lm = result.hand_landmarks[0]
                wrist = lm[0]

                def dist(p):
                    return ((p.x - wrist.x) ** 2 + (p.y - wrist.y) ** 2) ** 0.5

                for tip, pip in zip(self.FINGER_TIPS, self.FINGER_PIPS):
                    if dist(lm[tip]) > dist(lm[pip]) * 1.15:
                        fingers_up += 1

                palm_open = fingers_up >= MIN_FINGERS

                h, w = frame.shape[:2]
                pts = [(int(p.x * w), int(p.y * h)) for p in lm]
                for a, b in HAND_CONNECTIONS:
                    cv2.line(frame, pts[a], pts[b], (80, 220, 80), 2)
                for p in pts:
                    cv2.circle(frame, p, 4, (0, 0, 255), -1)

            cv2.putText(frame, f"{fingers_up}" + (" OPEN" if palm_open else ""), (10, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 2,
                        (0, 255, 0) if palm_open else (255, 255, 255), 4)
            small = cv2.resize(frame, (PREV_W, PREV_H))
            preview = cv2.cvtColor(small, cv2.COLOR_BGR2RGB).tobytes()

            now = time.time()
            with self._lock:
                self.fingers_up = fingers_up
                self.palm_open = palm_open
                if fingers_up <= FIST_MAX:
                    self._was_open = False
                if palm_open and not self._was_open:
                    if (now - self._last_flap_t) > PALM_COOLDOWN:
                        self.flap_triggered = True
                        self._last_flap_t = now
                    self._was_open = True
                self._preview = preview

        landmarker.close()