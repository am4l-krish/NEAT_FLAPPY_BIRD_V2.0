import random
import pygame
from settings import *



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

class World:
    def __init__(self):
        self.reset()

    def reset(self):
        self.bird = Bird()
        self.pipes = []
        self.score = 0
        self.state = "waiting"      # "waiting" | "playing" | "dead"
        self.frame = 0
        self.last_pipe_frame = 0

    def flap(self):
        if self.state == "waiting":
            self.state = "playing"
        if self.state == "playing":
            self.bird.flap()

    def step(self):
        if self.state != "playing":
            return

        self.bird.update()

        self.frame += 1
        if self.frame - self.last_pipe_frame >= PIPE_INTERVAL_FRAMES:
            self.pipes.append(Pipe(SCREEN_W + 10))
            self.last_pipe_frame = self.frame

        for pipe in self.pipes:
            pipe.update()
            if pipe.collides(self.bird.get_rect()):
                self.state = "dead"
                return
            if not pipe.passed and pipe.x + PIPE_WIDTH < self.bird.x:
                pipe.passed = True
                self.score += 1

        self.pipes = [p for p in self.pipes if not p.off_screen()]

        if self.bird.y + BIRD_RADIUS >= GROUND_Y:
            self.state = "dead"

    def next_pipe(self):
        for p in self.pipes:
            if p.x + PIPE_WIDTH > self.bird.x:
                return p
        return None