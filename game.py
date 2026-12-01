"""
Flappy Bird — Hand Tracking (MediaPipe Tasks API)
==================================================
Controls:
  - Open your palm fully     → flap
  - Close your fist          → ready for next flap
  - SPACE or UP arrow        → flap (keyboard fallback)
  - ESC                      → quit

Setup (once, in the game folder):
  curl -L -o hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
"""

import os
import pygame
import random
import threading
import time
import sys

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

# ─────────────────────────── CONSTANTS ───────────────────────────────────────
SCREEN_W, SCREEN_H = 480, 640
FPS            = 60
GRAVITY        = 0.5
FLAP_STRENGTH  = -10
HEIGHT_PENALTY = 0.1     # 0 = same flap everywhere, higher = weaker flaps near the top
MAX_FALL_SPEED = 7      # cap on downward speed so one missed flap isn't instantly fatal
HITBOX_SHRINK  = 5     # pixels trimmed off the bird's hitbox radius (bigger = more forgiving)
FIST_MAX       = 2       # fingers up at or below this count = closed hand (re-arms flap)
BIRD_RADIUS    = 20
PIPE_WIDTH     = 70
PIPE_GAP       = 175
PIPE_SPEED     = 3
PIPE_INTERVAL  = 1500
GROUND_Y       = SCREEN_H - 60

PALM_COOLDOWN  = 0.35
MIN_FINGERS    = 3
CAM_W, CAM_H   = 640, 480
PREV_W, PREV_H = 192, 144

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

# Colours
SKY       = (112, 197, 206)
GROUND_C  = (222, 184, 135)
GREEN     = ( 84, 176,  84)
D_GREEN   = ( 60, 130,  60)
YELLOW    = (255, 220,  50)
ORANGE    = (230, 130,  30)
WHITE     = (255, 255, 255)
BLACK     = (  0,   0,   0)
DARK_GRAY = ( 40,  40,  40)
LIME      = ( 50, 220,  80)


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

    # ── background thread ─────────────────────────────────────────────────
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

            frame    = cv2.flip(frame, 1)
            rgb      = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result   = landmarker.detect_for_video(mp_image, int((time.time() - t0) * 1000))

            fingers_up = 0
            palm_open  = False

            if result.hand_landmarks:
                lm = result.hand_landmarks[0]

                wrist = lm[0]

                def dist(p):
                    return ((p.x - wrist.x) ** 2 + (p.y - wrist.y) ** 2) ** 0.5

                # A finger is "up" if its tip is clearly farther from the wrist than its middle joint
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
                        cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0) if palm_open else (255, 255, 255), 4)
            small   = cv2.resize(frame, (PREV_W, PREV_H))
            preview = cv2.cvtColor(small, cv2.COLOR_BGR2RGB).tobytes()

            now = time.time()
            with self._lock:
                self.fingers_up = fingers_up
                self.palm_open  = palm_open
                if fingers_up <= FIST_MAX:
                    self._was_open = False            # fist (or no hand): re-arm
                if palm_open and not self._was_open:
                    if (now - self._last_flap_t) > PALM_COOLDOWN:
                        self.flap_triggered = True
                        self._last_flap_t   = now
                    self._was_open = True             # must make a fist before next flap
                self._preview  = preview

        landmarker.close()


# ─────────────────────────── BIRD ────────────────────────────────────────────
class Bird:
    def __init__(self):
        self.x   = SCREEN_W // 3
        self.y   = float(SCREEN_H // 2)
        self.vel = 0.0

    def flap(self):
        # Full strength at the ground, weaker as the bird gets higher
        height = max(0.0, min(1.0, 1 - self.y / GROUND_Y))   # 0 = bottom, 1 = top
        self.vel = FLAP_STRENGTH * (1 - HEIGHT_PENALTY * height)

    def update(self):
        self.vel = min(self.vel + GRAVITY, MAX_FALL_SPEED)
        self.y   += self.vel
        if self.y - BIRD_RADIUS <= 0:
            self.y, self.vel = float(BIRD_RADIUS), 0.0

    def get_rect(self):
        r = BIRD_RADIUS - HITBOX_SHRINK
        return pygame.Rect(self.x - r, self.y - r, r * 2, r * 2)

    def draw(self, surf):
        x, y = int(self.x), int(self.y)
        wing_y = y + max(-6, min(int(self.vel * 0.5), 6))
        pygame.draw.ellipse(surf, ORANGE, (x - BIRD_RADIUS, wing_y, BIRD_RADIUS, 10))
        pygame.draw.circle(surf, YELLOW, (x, y), BIRD_RADIUS)
        pygame.draw.circle(surf, ORANGE, (x, y), BIRD_RADIUS, 2)
        pygame.draw.circle(surf, WHITE,  (x + 8, y - 6), 6)
        pygame.draw.circle(surf, BLACK,  (x + 9, y - 5), 3)
        pygame.draw.polygon(surf, ORANGE,
                            [(x + BIRD_RADIUS - 2, y),
                             (x + BIRD_RADIUS + 10, y - 3),
                             (x + BIRD_RADIUS + 10, y + 4)])


# ─────────────────────────── PIPE ────────────────────────────────────────────
class Pipe:
    def __init__(self, x):
        self.x      = x
        self.gap_y  = random.randint(140, GROUND_Y - 140)
        self.passed = False

    def update(self):  self.x -= PIPE_SPEED
    def off_screen(self): return self.x + PIPE_WIDTH < 0

    def get_rects(self):
        top = pygame.Rect(self.x, 0, PIPE_WIDTH, self.gap_y - PIPE_GAP // 2)
        bot = pygame.Rect(self.x, self.gap_y + PIPE_GAP // 2,
                          PIPE_WIDTH, GROUND_Y - (self.gap_y + PIPE_GAP // 2))
        return top, bot

    def collides(self, bird_rect):
        t, b = self.get_rects()
        return bird_rect.colliderect(t) or bird_rect.colliderect(b)

    def draw(self, surf):
        top, bot = self.get_rects()
        for rect in (top, bot):
            pygame.draw.rect(surf, GREEN,   rect)
            pygame.draw.rect(surf, D_GREEN, rect, 3)
        cap_h = 18
        for cap_y in (top.bottom - cap_h, bot.top):
            pygame.draw.rect(surf, GREEN,   (self.x - 4, cap_y, PIPE_WIDTH + 8, cap_h))
            pygame.draw.rect(surf, D_GREEN, (self.x - 4, cap_y, PIPE_WIDTH + 8, cap_h), 3)


# ─────────────────────────── GAME ────────────────────────────────────────────
class Game:
    def __init__(self, tracker: HandTracker):
        pygame.init()
        self.screen   = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Flappy Bird — Hand Tracking")
        self.clock    = pygame.time.Clock()
        self.font_big = pygame.font.SysFont("Arial", 48, bold=True)
        self.font_med = pygame.font.SysFont("Arial", 28, bold=True)
        self.font_sm  = pygame.font.SysFont("Arial", 20)
        self.tracker  = tracker
        self.best     = 0
        self.reset()

    def reset(self):
        self.bird      = Bird()
        self.pipes     = []
        self.score     = 0
        self.state     = "waiting"
        self.last_pipe = pygame.time.get_ticks()

    def do_flap(self):
        if self.state == "waiting":
            self.state = "playing"
        if self.state == "playing":
            self.bird.flap()

    def do_restart(self):
        if self.state == "dead":
            self.reset()

    def update(self):
        if self.state != "playing":
            return
        self.bird.update()
        now = pygame.time.get_ticks()
        if now - self.last_pipe > PIPE_INTERVAL:
            self.pipes.append(Pipe(SCREEN_W + 10))
            self.last_pipe = now
        for pipe in self.pipes:
            pipe.update()
            if pipe.collides(self.bird.get_rect()):
                self._die(); return
            if not pipe.passed and pipe.x + PIPE_WIDTH < self.bird.x:
                pipe.passed = True
                self.score += 1
        self.pipes = [p for p in self.pipes if not p.off_screen()]
        if self.bird.y + BIRD_RADIUS >= GROUND_Y:
            self._die()

    def _die(self):
        self.state = "dead"
        self.best  = max(self.best, self.score)

    def render(self):
        self.screen.fill(SKY)
        for pipe in self.pipes:
            pipe.draw(self.screen)
        pygame.draw.rect(self.screen, GROUND_C, (0, GROUND_Y, SCREEN_W, SCREEN_H - GROUND_Y))
        pygame.draw.line(self.screen, D_GREEN, (0, GROUND_Y), (SCREEN_W, GROUND_Y), 3)
        self.bird.draw(self.screen)
        self._text(str(self.score), self.font_big, WHITE, SCREEN_W // 2, 50, shadow=True)
        self._draw_hand_hud()
        self._draw_preview()

        if self.state == "waiting":
            self._overlay("FLAPPY BIRD", "Open palm to start", "Hand Tracking Edition")
        elif self.state == "dead":
            self._overlay("GAME OVER",
                          f"Score: {self.score}    Best: {self.best}",
                          "Open palm to restart")
        pygame.display.flip()

    def _draw_preview(self):
        data = self.tracker.get_preview() if self.tracker.camera_ok else None
        if data is None:
            return
        surf = pygame.image.frombuffer(data, (PREV_W, PREV_H), "RGB")
        self.screen.blit(surf, (8, 8))
        pygame.draw.rect(self.screen, DARK_GRAY, (8, 8, PREV_W, PREV_H), 2)

    def _draw_hand_hud(self):
        fingers, palm_open = self.tracker.get_status() if self.tracker.camera_ok else (0, False)
        bg = pygame.Rect(SCREEN_W - 145, 8, 137, 42)
        pygame.draw.rect(self.screen, DARK_GRAY, bg, border_radius=8)
        seg_w = 22
        for i in range(4):
            col = LIME if i < fingers else (80, 80, 80)
            pygame.draw.rect(self.screen, col,
                             pygame.Rect(SCREEN_W - 140 + i * (seg_w + 4), 22, seg_w, 20),
                             border_radius=4)
        if not self.tracker.camera_ok:
            label, lc = "NO CAM", (120, 120, 120)
        elif palm_open:
            label, lc = "FLAP!", LIME
        else:
            label, lc = f"{fingers}/4 fingers", (180, 180, 180)
        self._text(label, self.font_sm, lc, SCREEN_W - 76, 13)

    def _overlay(self, title, line1, line2):
        s = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        s.fill((0, 0, 0, 145))
        self.screen.blit(s, (0, 0))
        self._text(title, self.font_big, WHITE,  SCREEN_W // 2, SCREEN_H // 2 - 70, shadow=True)
        self._text(line1, self.font_med, YELLOW, SCREEN_W // 2, SCREEN_H // 2)
        self._text(line2, self.font_sm,  WHITE,  SCREEN_W // 2, SCREEN_H // 2 + 46)

    def _text(self, txt, font, color, x, y, shadow=False):
        if shadow:
            s = font.render(txt, True, BLACK)
            self.screen.blit(s, s.get_rect(center=(x + 2, y + 2)))
        surf = font.render(txt, True, color)
        self.screen.blit(surf, surf.get_rect(center=(x, y)))

    # ── main loop ─────────────────────────────────────────────────────────
    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._quit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self._quit()
                    if event.key in (pygame.K_SPACE, pygame.K_UP):
                        if self.state == "dead": self.do_restart()
                        else: self.do_flap()

            if self.tracker.consume_flap():
                if self.state == "dead": self.do_restart()
                else: self.do_flap()

            self.update()
            self.render()
            self.clock.tick(FPS)

    def _quit(self):
        self.tracker.stop()
        pygame.quit()
        sys.exit()


# ─────────────────────────── ENTRY POINT ─────────────────────────────────────
if __name__ == "__main__":
    tracker = HandTracker()
    tracker.start()
    Game(tracker).run()