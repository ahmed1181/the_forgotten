"""Sky Canyon - every tunable number lives here."""

# ---------------------------------------------------------------- window ---
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FULLSCREEN = False
FPS_CAP = 60            # frames per second limit (0 = uncapped)
MULTISAMPLE = 4         # anti-aliasing samples (0 = off)
FOV = 65.0
NEAR_CLIP = 1.0
FAR_CLIP = 700.0

# ---------------------------------------------------------------- flight ---
START_HEIGHT = 10.0
FORWARD_SPEED_START = 32.0       # world units per second
FORWARD_SPEED_MAX = 75.0
SPEED_INCREASE_PER_SEC = 0.6     # forward speed slowly ramps up
BOOST_MULTIPLIER = 1.6
BOOST_FOV = 12.0                 # extra field of view while boosting (speed effect)
LATERAL_SPEED = 18.0             # sideways speed at full roll (MAX_ANGLE_DEG)
CLIMB_SPEED = 18.0               # vertical speed at full pitch (same as LATERAL_SPEED)
VELOCITY_RESPONSE = 6.0          # how fast sideways/vertical speed reaches the target (higher = snappier)
MAX_HEIGHT = 32.0                # plane can't fly higher than this
MIN_HEIGHT = 0.7                 # below this the plane hits the road
PLANE_HALF_WINGSPAN = 2.4        # used for building collisions
VISUAL_PITCH_SCALE = 1.0         # how much the model pitches vs. the input
VISUAL_YAW_SCALE = 0.25          # slight yaw into turns
WALL_BOUNCE = 2.5                # pushed this far from the wall after a crash
ROAD_BOUNCE_HEIGHT = 5.0         # put back at this height after hitting the road

# ---------------------------------------------------------------- camera ---
CAMERA_BACK = 13.0               # distance behind the plane
CAMERA_HEIGHT = 4.5              # height above the plane
CAMERA_FOLLOW_X = 0.7            # fraction of the plane's x the camera follows
CAMERA_FOLLOW_Y = 0.7            # fraction of height changes the camera follows (so climbing is visible)
CAMERA_LOOK_AHEAD = 25.0
CAMERA_LOOK_UP = 1.2
CAMERA_SMOOTHING = 6.0           # higher = snappier camera
CAMERA_ROLL_SCALE = 0.1          # camera leans with the plane

# ---------------------------------------------------------------- game -----
LIVES = 3
INVINCIBLE_SEC = 2.0
FLASH_SEC = 0.4
SHAKE_SEC = 0.5
SHAKE_AMOUNT = 0.8
RESTART_DELAY_SEC = 0.8          # ignore restart input right after game over/win
MESSAGE_SEC = 1.2

# ---------------------------------------------------------------- rings ----
RING_COUNT = 30
RING_SPACING = 95.0
FIRST_RING_DISTANCE = 160.0
RINGS_AHEAD = 6                  # how many rings exist ahead of the plane
RING_RADIUS = 3.4
RING_TUBE = 0.38
RING_HIT_RADIUS = 3.6            # plane centre must be within this of the ring centre
RING_X_RANGE = 8.0               # rings are placed between -X and +X
RING_Y_MIN = 4.5
RING_Y_MAX = 25.0
RING_POINTS = 100                # points per ring, times the combo multiplier
MAX_MULTIPLIER = 10
RING_POP_SEC = 0.5

# ---------------------------------------------------------------- controller
SERIAL_BAUD = 115200
DEAD_ZONE_DEG = 2.0
MAX_ANGLE_DEG = 45.0
SMOOTHING = 0.12                 # value += (target - value) * SMOOTHING per 60 Hz frame (lower = smoother)
SENSITIVITY = 1.0
RESPONSE_EXPONENT = 2.0          # 1 = linear, 2 = value*abs(value): fine control near level, fast at big tilts
# Axis mapping - fix these if tilting moves the plane the wrong way.
# They can also be toggled in-game with F1 / F2 / F3 (the console prints the line to paste here).
SWAP_AXES = False                # controller's pitch and roll are swapped
INVERT_ROLL = True               # tilt right makes the plane go left
INVERT_PITCH = False             # front up makes the plane dive
BUTTON_ACTIVE_LOW = False        # True if the board sends 0 when the button is pressed (toggle in-game with F4)
RECONNECT_INTERVAL_SEC = 1.5
CONTROLLER_STALE_SEC = 0.5       # no data for this long -> keyboard takes over
PORT_KEYWORDS = ("arduino", "ch340", "ch341", "cp210", "usb serial", "usb-serial",
                 "ftdi", "wch", "usb2.0-serial")
PORT_VIDS = (0x2341, 0x2A03, 0x1A86, 0x10C4, 0x0403)   # Arduino, CH340, CP210x, FTDI

# keyboard fallback: simulated angles ramp up while a key is held
KEY_RAMP_DEG_PER_SEC = 130.0
KEY_RETURN_DEG_PER_SEC = 160.0

# ---------------------------------------------------------------- world ----
SEGMENT_LENGTH = 60.0
VIEW_DISTANCE = 480.0            # generate street this far ahead
KEEP_BEHIND = 40.0               # delete segments this far behind
STREET_HALF_WIDTH = 14.0         # building faces are at +/- this
ROAD_HALF_WIDTH = 9.0
SIDEWALK_HEIGHT = 0.25
LINE_HEIGHT = 0.04
DASH_LENGTH = 3.0
DASH_GAP = 3.0
BUILDING_MIN_WIDTH = 10.0
BUILDING_MAX_WIDTH = 22.0
BUILDING_MIN_HEIGHT = 38.0
BUILDING_MAX_HEIGHT = 95.0
BUILDING_MIN_DEPTH = 14.0
BUILDING_MAX_DEPTH = 26.0
WINDOW_HEIGHT_3D = 2.0
WINDOW_GAP_X = 1.3
WINDOW_GAP_Y = 1.6
WINDOW_MARGIN = 1.2
WINDOW_START_Y = 4.5
LIT_WINDOW_CHANCE = 0.35
ROOF_DETAIL_CHANCE = 0.55

FOG_START = 160.0
FOG_END = 460.0

# ---------------------------------------------------------------- colours --
SKY_TOP = (0.27, 0.15, 0.45)
SKY_MID = (0.68, 0.32, 0.58)
SKY_LOW = (0.98, 0.52, 0.52)
FOG_COLOR = (1.0, 0.68, 0.50)    # horizon colour, also used for fog
SUN_COLOR = (1.0, 0.92, 0.62)
HORIZON_SCREEN_Y = 0.45          # where the sky reaches the fog colour (0 top, 1 bottom)

ROAD_COLOR = (0.17, 0.17, 0.21)
SIDEWALK_COLOR = (0.75, 0.74, 0.76)
SIDEWALK_JOINT_COLOR = (0.63, 0.62, 0.65)
CURB_COLOR = (0.55, 0.54, 0.57)
DASH_COLOR = (1.0, 0.82, 0.15)
EDGE_LINE_COLOR = (0.9, 0.9, 0.88)

BUILDING_COLORS = [
    (0.98, 0.82, 0.35),   # yellow
    (0.96, 0.90, 0.74),   # cream
    (0.97, 0.58, 0.28),   # orange
    (0.86, 0.32, 0.28),   # red
    (0.55, 0.75, 0.92),   # light blue
    (0.95, 0.70, 0.55),   # peach
]
WINDOW_LIT_COLORS = [(1.0, 0.86, 0.42), (1.0, 0.93, 0.60), (1.0, 0.78, 0.35)]
WINDOW_DARK_COLOR = (0.20, 0.22, 0.32)
STOREFRONT_SHADE = 0.55
SHADE_TOP = 1.05
SHADE_LEFT_WALL = 0.92           # wall on the left side of the street (faces right)
SHADE_RIGHT_WALL = 0.78
SHADE_FRONT = 0.68

PLANE_BODY_COLOR = (0.88, 0.16, 0.16)
PLANE_WING_COLOR = (0.97, 0.97, 0.97)
PLANE_GLASS_COLOR = (0.25, 0.45, 0.7)
PLANE_PROP_COLOR = (0.15, 0.15, 0.17)

RING_NEXT_COLOR = (1.0, 0.85, 0.15)
RING_COLOR = (1.0, 0.55, 0.15)
RING_GLOW_COLOR = (1.0, 0.8, 0.3)
RING_MISSED_COLOR = (0.45, 0.3, 0.35)

HUD_PANEL_COLOR = (0.08, 0.06, 0.14, 0.72)
HUD_TEXT_COLOR = (255, 255, 255)
HUD_DIM_COLOR = (170, 160, 200)
HUD_ACCENT_COLOR = (255, 210, 80)
HEART_COLOR = (0.95, 0.2, 0.3)
HEART_LOST_COLOR = (0.35, 0.32, 0.4)
