import sys
import time
from game_logic import World

FRAMES = 5000

world = World()
world.flap()                      # start the game

deaths = 0
start = time.time()

for frame in range(FRAMES):
    if frame % 12 == 0:
        world.flap()
    world.step()
    if world.state == "dead":
        deaths += 1
        world.reset()
        world.flap()

elapsed = time.time() - start

print(f"{FRAMES} frames in {elapsed:.3f}s ({FRAMES / elapsed:,.0f} frames/sec)")
print(f"Deaths: {deaths}")
print("cv2 loaded:", "cv2" in sys.modules)