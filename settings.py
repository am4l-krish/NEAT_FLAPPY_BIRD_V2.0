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
PIPE_INTERVAL_FRAMES  = 90
GROUND_Y       = SCREEN_H - 60

PALM_COOLDOWN  = 0.35
MIN_FINGERS    = 3
CAM_W, CAM_H   = 640, 480
PREV_W, PREV_H = 192, 144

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

#--------------------------------------------------------------