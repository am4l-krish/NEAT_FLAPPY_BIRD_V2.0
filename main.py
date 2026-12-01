import sys
import pygame

from settings import *
from game_logic import World
from hand_tracker import HandTracker
from renderer import Renderer


class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Flappy Bird — Hand Tracking")
        self.clock = pygame.time.Clock()

        self.tracker = HandTracker()
        self.tracker.start()

        self.world = World()
        self.renderer = Renderer(self.screen)
        self.best = 0
        self.screen_name = "play"

    def handle_events(self):
        flap = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.quit()
                if event.key in (pygame.K_SPACE, pygame.K_UP):
                    flap = True
        if self.tracker.consume_flap():
            flap = True
        return flap

    def update_play(self, flap):
        if flap:
            if self.world.state == "dead":
                self.world.reset()
            else:
                self.world.flap()
        self.world.step()
        self.best = max(self.best, self.world.score)

    def run(self):
        while True:
            flap = self.handle_events()
            if self.screen_name == "play":
                self.update_play(flap)
                self.renderer.draw_play(self.world, self.tracker, self.best)
            self.clock.tick(FPS)

    def quit(self):
        self.tracker.stop()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    App().run()