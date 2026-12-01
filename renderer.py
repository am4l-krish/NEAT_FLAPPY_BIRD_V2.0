import pygame
from settings import *


class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.font_big = pygame.font.SysFont("Arial", 48, bold=True)
        self.font_med = pygame.font.SysFont("Arial", 28, bold=True)
        self.font_sm = pygame.font.SysFont("Arial", 20)

    def draw_play(self, world, tracker, best):
        self.screen.fill(SKY)
        for pipe in world.pipes:
            self.draw_pipe(pipe)
        pygame.draw.rect(self.screen, GROUND_C, (0, GROUND_Y, SCREEN_W, SCREEN_H - GROUND_Y))
        pygame.draw.line(self.screen, D_GREEN, (0, GROUND_Y), (SCREEN_W, GROUND_Y), 3)
        self.draw_bird(world.bird)
        self._text(str(world.score), self.font_big, WHITE, SCREEN_W // 2, 50, shadow=True)
        self._draw_hand_hud(tracker)
        self._draw_preview(tracker)

        if world.state == "waiting":
            self._overlay("FLAPPY BIRD", "Open palm to start", "Hand Tracking Edition")
        elif world.state == "dead":
            self._overlay("GAME OVER",
                          f"Score: {world.score}    Best: {best}",
                          "Open palm to restart")
        pygame.display.flip()

    def _draw_hand_hud(self, tracker):
        fingers, palm_open = tracker.get_status() if tracker.camera_ok else (0, False)
        bg = pygame.Rect(SCREEN_W - 145, 8, 137, 42)
        pygame.draw.rect(self.screen, DARK_GRAY, bg, border_radius=8)
        seg_w = 22
        for i in range(4):
            col = LIME if i < fingers else (80, 80, 80)
            pygame.draw.rect(self.screen, col,
                             pygame.Rect(SCREEN_W - 140 + i * (seg_w + 4), 22, seg_w, 20),
                             border_radius=4)
        if not tracker.camera_ok:
            label, lc = "NO CAM", (120, 120, 120)
        elif palm_open:
            label, lc = "FLAP!", LIME
        else:
            label, lc = f"{fingers}/4 fingers", (180, 180, 180)
        self._text(label, self.font_sm, lc, SCREEN_W - 76, 13)

    def _draw_preview(self, tracker):
        data = tracker.get_preview() if tracker.camera_ok else None
        if data is None:
            return
        surf = pygame.image.frombuffer(data, (PREV_W, PREV_H), "RGB")
        self.screen.blit(surf, (8, 8))
        pygame.draw.rect(self.screen, DARK_GRAY, (8, 8, PREV_W, PREV_H), 2)

    def _overlay(self, title, line1, line2):
        s = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        s.fill((0, 0, 0, 145))
        self.screen.blit(s, (0, 0))
        self._text(title, self.font_big, WHITE, SCREEN_W // 2, SCREEN_H // 2 - 70, shadow=True)
        self._text(line1, self.font_med, YELLOW, SCREEN_W // 2, SCREEN_H // 2)
        self._text(line2, self.font_sm, WHITE, SCREEN_W // 2, SCREEN_H // 2 + 46)

    def _text(self, txt, font, color, x, y, shadow=False):
        if shadow:
            s = font.render(txt, True, BLACK)
            self.screen.blit(s, s.get_rect(center=(x + 2, y + 2)))
        surf = font.render(txt, True, color)
        self.screen.blit(surf, surf.get_rect(center=(x, y)))

    def draw_bird(self, bird):
        surf = self.screen
        x, y = int(bird.x), int(bird.y)
        wing_y = y + max(-6, min(int(bird.vel * 0.5), 6))
        pygame.draw.ellipse(surf, ORANGE, (x - BIRD_RADIUS, wing_y, BIRD_RADIUS, 10))
        pygame.draw.circle(surf, YELLOW, (x, y), BIRD_RADIUS)
        pygame.draw.circle(surf, ORANGE, (x, y), BIRD_RADIUS, 2)
        pygame.draw.circle(surf, WHITE, (x + 8, y - 6), 6)
        pygame.draw.circle(surf, BLACK, (x + 9, y - 5), 3)
        pygame.draw.polygon(surf, ORANGE,
                            [(x + BIRD_RADIUS - 2, y),
                             (x + BIRD_RADIUS + 10, y - 3),
                             (x + BIRD_RADIUS + 10, y + 4)])

    def draw_pipe(self, pipe):
        surf = self.screen
        top, bot = pipe.get_rects()
        for rect in (top, bot):
            pygame.draw.rect(surf, GREEN, rect)
            pygame.draw.rect(surf, D_GREEN, rect, 3)
        cap_h = 18
        for cap_y in (top.bottom - cap_h, bot.top):
            pygame.draw.rect(surf, GREEN, (pipe.x - 4, cap_y, PIPE_WIDTH + 8, cap_h))
            pygame.draw.rect(surf, D_GREEN, (pipe.x - 4, cap_y, PIPE_WIDTH + 8, cap_h), 3)