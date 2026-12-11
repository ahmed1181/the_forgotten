"""Central tuning values. Change numbers here to rebalance the game."""

WIDTH, HEIGHT = 1280, 720
TITLE = "THE FORGOTTEN"
MSAA_SAMPLES = 4           # anti-aliasing; set 0 or 2 if the frame rate is low
ANISOTROPY = 4             # texture sharpness at grazing angles (1 = off, 8 = sharpest but slower)
UI_HEIGHT = 720.0          # virtual height of the HUD coordinate system

# --- Player -----------------------------------------------------------------
PLAYER_HEIGHT = 1.65
EPISODE_FOV = 60.0                 # vertical degrees (about 91 across at 16:9)
PLAYER_RADIUS = 0.28
WALK_SPEED = 4.0
SPRINT_SPEED = 6.6
MOUSE_SENSITIVITY = 0.10
MAX_HEALTH = 3

STAMINA_DRAIN = 1.0 / 4.5          # full bar lasts 4.5 s of sprinting
STAMINA_REGEN_MOVING = 0.16        # per second while walking
STAMINA_REGEN_IDLE = 0.30          # per second while standing still
STAMINA_REGEN_DELAY = 0.8          # seconds before regeneration starts
STAMINA_RECOVER_THRESHOLD = 0.25   # after exhaustion, sprint again above this

# --- House ------------------------------------------------------------------
LEVEL_Y = {-1: -3.0, 0: 0.0, 1: 3.0, 2: 6.0}   # cellar, ground, upper floor, attic
ROOM_HEIGHT = 2.8
WALL_T = 0.10                          # each room owns the inner 10 cm of its walls
DOOR_W = 1.0
DOOR_H = 2.1
ARCH_H = 2.35
INTERACT_RANGE = 2.2
ESCAPE_KEYS = ("front_key", "gate_key")    # what you need to walk out (the pantry key leads to the front key)
NUM_LIGHTS = 12                        # point lights per frame (nearest visible ones)
YARD = (-10.0, -10.0, 31.0, 27.0)      # fenced property (x0, z0, x1, z1)
GATE_X = (8.5, 11.5)
GATE_Z = 28.0                          # walking past this line (beyond the padlocked gate) = escaped

# --- Sound ------------------------------------------------------------------
MASTER_VOLUME = 1.0
# Per-sound loudness multipliers (0..1). Downloaded files vary a lot in loudness, so if one is
# too loud or too quiet, change its number here (names are listed in assets/sounds/README.txt).
SOUND_VOLUMES = {
    "menu_music": 0.60, "ambient_house": 0.50, "ambient_forest": 0.50, "chase_music": 0.70,
    "gunshot": 1.0, "heartbeat": 0.8,
}

# --- Survival (Phase 3) ---------------------------------------------------------
MAX_HEALTH = 3
INVULN_TIME = 2.5                  # seconds of protection after the killer hits you
CROUCH_HEIGHT = 1.0
CROUCH_SPEED = 2.0
BREATH_TIME = 6.0                  # seconds you can hold your breath while hiding
BREATH_REGEN = 4.0                 # seconds to recover a full breath
# noise you make (metres): the killer investigates anything he hears inside this radius
NOISE_WALK, NOISE_SPRINT, NOISE_CROUCH = 6.0, 12.0, 2.5
NOISE_DOOR, NOISE_PICKUP, NOISE_UNLOCK, NOISE_GASP = 7.0, 3.0, 5.0, 6.0

# --- The killer -----------------------------------------------------------------
KILLER_WAKE_DELAY = 25.0
KILLER_SPAWN = (24.0, 14.7, 0)     # x, z, level: the garage, in front of your car
KILLER_RADIUS = 0.28               # same size as the player, so he fits where you fit
KILLER_PATROL_SPEED = 1.5
KILLER_INVESTIGATE_SPEED = 2.3
KILLER_SEARCH_SPEED = 2.0
KILLER_CHASE_SPEED = 4.4           # faster than walking (4.0), slower than sprinting (6.6)
KILLER_SIGHT_RANGE = 14.0
KILLER_FOV_DEG = 130.0
KILLER_NEAR_SENSE = 2.5            # he notices you within this range even from behind
KILLER_LOSE_TIME = 3.5             # seconds without seeing you before he gives up the chase
KILLER_ATTACK_RANGE = 1.3
KILLER_WINDUP = 0.5
KILLER_RECOVER = 0.9
KILLER_PAUSE = (2.5, 4.0)          # how long he looks around after reaching a room
KILLER_CHECK_CHANCE = 0.5          # chance he opens a hiding spot while searching a room
KILLER_BREATH_FACTOR = 0.3         # ...multiplied by this if you are holding your breath

# --- Items, the gun and the rats (Phase 4) ---------------------------------------
GUN_STUN_TIMES = (12.0, 8.0, 5.0, 3.0)   # seconds he stays down: 1st shot, 2nd, 3rd, every later one
GUN_COOLDOWN = 0.7                       # seconds between shots
GUN_RANGE = 30.0
NOISE_GUNSHOT = 30.0                     # everybody hears a gunshot
MELEE_RANGE = 1.5
MELEE_COOLDOWN = 0.45
NOISE_MELEE = 3.0
NOISE_CAR_PART = 6.0                     # clanking around in the engine bay
NOISE_ENGINE = 40.0
RAT_FIRST_DELAY = 45.0                   # seconds of play before the first rat can show up
RAT_SPAWN_EVERY = (30.0, 60.0)           # a new rat now and then (random in this range)
RAT_MAX = 3                              # never more than this many at once
RAT_SPEED = 2.6                          # slower than walking (4.0)
RAT_HP = 1                               # one stomp or one bullet
RAT_BITE_RANGE = 0.75
RAT_BITE_WINDUP = 0.45
RAT_BITE_COOLDOWN = 1.6
RAT_LIFETIME = 75.0                      # wanders off if it never reaches you
CAR_DRIVE_TIME = 6.0                     # length of the drive-away ending

# ---------------------------------------------------------------------------------------------
# ---------------------------------------------------------------------------------------------
# LAST ROUND - the arcade shooting gallery in the gas station (game/minigame). Tune it here.
GALLERY = dict(
    mag_size=7,                 # rounds per magazine
    spare_mags=3,               # spare magazines at the start of every level
    reload_time=1.2,            # seconds (you cannot fire while reloading)
    fire_cooldown=0.11,         # fastest trigger
    slide_speed=(0.5, 0.9),     # rad/s of sliding targets: levels 4-6, junkyard
    popup_up=(1.5, 3.0),        # seconds a pop-up target stays up (shortest, longest)
    points={"bull": 100, "inner": 50, "outer": 25, "edge": 10},
    decoy_penalty=100,
    combo_max=4,                # x2, x3, x4 for consecutive hits
    speed_bonus=40,             # points per second under the level's par time
    accuracy_bonus=600,         # times the level's accuracy (0..1)
    stars=(0.6, 0.85),          # accuracy for 2 and 3 stars
    eye=(0.0, 1.55, 0.0),       # the booth: where your eye is; the range runs toward -z
    aim_limit=(26.0, 13.0),     # degrees you can turn left/right and up/down
    render_height=480,          # pixels tall on the cabinet's monitor (the scene is scaled up)
    token_points=5000,          # a free token for every this many points in one sitting
    coffee_level=10,            # reaching this level: the clerk's coffee is on the house
    step=1.0 / 60.0,            # fixed update step
)
# ---------------------------------------------------------------------------------------------
# Episode 1 - THE HOUSE-SITTER, the 7-night version. Tuning by the menu's "EPISODE 1 DIFFICULTY".
#   noise_threshold: where the "he can hear you" line sits on the noise bar (0..1, higher = easier)
#   noise_hold:      seconds above the line before he comes to check
#   noise_gain:      everything you do is this loud
#   speed:           his walking / chasing speeds are multiplied by this
#   check:           chance he opens a hiding place while searching a room
#   pet_calm:        the cat panics less (fewer false alarms)
#   hints:           extra thoughts that point you the right way
EP1_DIFFICULTY = {
    "easy":   dict(noise_threshold=0.78, noise_hold=2.2, noise_gain=0.8, speed=0.85, check=0.35, pet_calm=True,
                   hints=True, sight=11.0),
    "normal": dict(noise_threshold=0.66, noise_hold=1.5, noise_gain=1.0, speed=1.0, check=0.5, pet_calm=False,
                   hints=True, sight=14.0),
    "hard":   dict(noise_threshold=0.55, noise_hold=1.0, noise_gain=1.2, speed=1.12, check=0.65, pet_calm=False,
                   hints=False, sight=16.0),
}
EP1_DIFFICULTIES = ("easy", "normal", "hard")
LISTEN_RANGE = 16.0            # metres you can hear him through a wall while listening (V)
LISTEN_RANGE_OPEN = 8.0        # ...when you are not pressed against a wall, door or hatch
LISTEN_SPEED = 0.35            # you move this much slower while listening
SLOW_OPEN_TIME = 0.9           # hold E this long to leave a hiding place quietly
NEAR_BAR_RANGE = 10.0          # outside a hiding place the small noise bar shows when he is this close
SIGHT_GLIMPSE = 0.6            # seconds a hidden sighting must be in view to count as "seen"
DETAIL_NOTICE = 1.2            # seconds you look at a changed thing before you "notice" it
FEED_FPS = 10.0                # the phone's camera feed refresh rate (frames per second)
FEED_SIZE = (160, 120)
FEED_IR = 0.22                  # a night-vision camera's infrared lamp (lights what is near it)
EP1_PRUITT_POLICE = 300.0      # night 7: if you told Mrs. Pruitt everything, the sheriff comes anyway

# Graphics quality (menu: GRAPHICS QUALITY). Each effect can be switched off on a weak GPU.
QUALITY = {
    # scale: the 3D image's size when the retro filter is OFF (1.0 = full window resolution; the HUD
    # stays sharp either way). 1080p on an Intel UHD 630 needs about 0.75 for a steady 60 FPS.
    "low":    dict(scale=0.6, render_height=360, dust=False, shafts=False, rain=True, bloom=0.0, shadows=False, mist=False,
                   feed_fps=5.0),
    "medium": dict(scale=0.75, render_height=405, dust=False, shafts=True, rain=True, bloom=0.0, shadows=True, mist=True,
                   feed_fps=10.0),
    "high":   dict(scale=1.0, render_height=480, dust=True, shafts=True, rain=True, bloom=0.55, shadows=True, mist=True,
                   feed_fps=12.0),
}
# ULTRA only changes Episode 3's outdoor renderer (4K shadows, longer view); the older episodes use HIGH
QUALITY["ultra"] = dict(QUALITY["high"])
QUALITIES = ("low", "medium", "high", "ultra")
SCARE_LEVELS = ("full", "reduced", "off")
HIGHLIGHT_LEVELS = ("off", "subtle", "strong")        # Episode 3 interaction highlight (campfire/highlight.py)

SOUND_VOLUMES.update({
    "gal_shot": 1.0, "gal_music_loop": 0.35, "gal_crt_hum": 0.35, "gal_amb_range": 0.5,
    "gal_amb_junkyard": 0.5, "gal_amb_forest": 0.55, "gal_casing": 0.5, "gal_click": 0.6,
})
# Episode 3 (every sound is normalised to the same peak: these set how loud each one really is)
SOUND_VOLUMES.update({
    "fire_crackle": 0.45, "fire_big": 0.6, "fire_ignite": 0.6, "match_strike": 0.5, "zipper": 0.75,
    "tent_rustle": 0.35, "twig_snap": 0.9, "owl": 0.35, "lake_lap": 0.4, "step_leaves": 0.4,
    "step_gravel": 0.35, "step_grass": 0.22, "step_needles": 0.28, "step_mud": 0.3, "wood_drop": 0.6,
    "pen_scratch": 0.4, "lantern_creak": 0.3, "camp_amb": 0.55, "dusk_amb": 0.5, "stinger_low": 0.8,
    "tent_flap": 0.4, "tent_flap_light": 0.25, "insects_night": 0.3, "lantern_hiss": 0.35, "bag_rustle": 0.45,
})
