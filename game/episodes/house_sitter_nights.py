"""Episode 1 - THE HOUSE-SITTER: the data behind the seven nights (no code, only tables).

DETAILS    the "wrong details": small things that change between nights (game/wrong_details.py)
SIGHTINGS  the twelve chances to glimpse the one real man in hiding (game/stalker.py)
MOUNTS     where the cheap cameras can go (game/cameras.py); FOOTAGE his walk on night 5 (the clips)
SHUTTERS   the storm shutters on night 4 (plank panels over three windows)
"""
import math

FINALE = 7                 # the last night (the old night 3)

# ------------------------------------------------------------------ wrong details
# before/after: (x, y above the room floor, z, yaw in the layout's degrees); None = not there
DETAILS = [
    dict(id="kitchen_chair", night=2, room="kitchen", asset="dining_chair_02", solid=(0.45, 0.45),
         before=(3.6, 0.0, 5.95, 0.0), after=(3.15, 0.0, 5.55, 35.0)),
    dict(id="mug_sink", night=3, room="kitchen", asset="metal_jug", scale=0.8, look_y=0.1,
         before=(3.3, 0.93, 3.45, 0.0), after=(2.6, 0.8, 3.5, 60.0)),
    dict(id="rocking_chair", night=3, room="living", asset="Rockingchair_01",
         before=(5.6, 0.0, 15.1, 155.0), after=(4.9, 0.0, 14.5, 0.0)),
    dict(id="hall_frame", night=4, room="uphall", asset="standing_picture_frame_01", look_y=0.1,
         before=(11.0, 0.67, 3.3, 0.0), after=(11.0, 0.67, 3.36, 0.0), tilt_after=-88.0),
    dict(id="ottoman", night=4, room="master", asset="Ottoman_01", scale=0.9,
         before=(16.5, 0.0, 6.0, 0.0), after=(18.7, 0.0, 6.6, 30.0)),
    dict(id="duck", night=4, room="bathroom", asset="rubber_duck_toy", scale=0.4, look_y=0.05,
         before=(0.45, 0.55, 12.9, 30.0), after=(3.35, 0.0, 12.0, 200.0)),
    dict(id="tea_set", night=5, room="dining", asset="tea_set_01", scale=0.6, look_y=0.1,
         before=(17.2, 0.88, 12.75, 20.0), after=(15.7, 0.88, 12.45, 200.0)),
    dict(id="guest_chair", night=5, room="guest", asset="dining_chair_02", solid=(0.45, 0.45),
         before=(5.4, 0.0, 7.85, 0.0), after=(3.0, 0.0, 5.3, 90.0)),
    dict(id="basement_light", night=5, room="basement", kind="light"),
    dict(id="boots", night=6, room="entrance", asset="rubber_boots", look_y=0.15,
         before=(8.55, 0.0, 15.65, 180.0), after=(9.4, 0.0, 11.6, 160.0), tint=(0.55, 0.45, 0.35)),
    dict(id="guest_frame", night=6, room="guest", asset="standing_picture_frame_02", look_y=0.1,
         before=(2.25, 0.56, 3.4, 0.0), after=(2.25, 0.56, 3.45, 0.0), tilt_after=-88.0),
    # red herrings (Biscuit, the old house): changed, but not counted
    dict(id="plant", night=4, room="dining", asset="potted_plant_02", herring=True,
         before=(13.55, 0.0, 15.45, 0.0), after=(13.7, 0.0, 15.3, 0.0), tilt_after=80.0),
    dict(id="broom", night=3, room="kitchen", asset="plastic_broom", herring=True,
         before=(0.35, 0.0, 8.55, 15.0), after=(0.6, 0.0, 8.3, 70.0), tilt_after=84.0),
]

# ------------------------------------------------------------------ hidden sightings (12)
# Each one is an OPPORTUNITY for the one real man (game/stalker.py), not a fixed picture:
#   where you must be (rooms / region, your level), what he may hide behind (cover kinds, name prefixes,
#   cover_level), how far (dist), how much of him shows (pose: peek 1-2 body points, half 3-5,
#   stand 6-8), a condition (when), how close you may come before he backs off (near), how wide around
#   your view he may choose cover (cone, degrees), appearances per night (max) and the cooldown.
SIGHTINGS = [
    # night 1: watering the plants (the sunroom) or at the kitchen / living room windows - a sliver by a
    # trunk at the edge of the woods (the A4 check: from the kitchen counter the small window shows no trunk
    # in range, so the sunroom where the plants are is part of it)
    dict(id="s_kitchen_trees", night=1, rooms=("sunroom", "kitchen", "living"), level=0, cover=("trunk",),
         dist=(11.0, 22.0), pose="peek", near=6.0, cone=180.0),
    # night 1: the end of the driveway, half-hidden at the tree line (moonlight)
    dict(id="s_driveway_end", night=1, region=(2.0, 17.0, 20.0, 34.0), level=0, cover=("trunk",),
         dist=(12.0, 30.0), pose="half", near=8.0, cone=180.0),
    # night 2: the trees behind the gas station (the canopy lights reach them)
    dict(id="s_station_trees", night=2, region=(-140.0, 46.0, -100.0, 75.0), level=0, cover=("trunk",),
         dist=(10.0, 26.0), pose="peek", near=8.0, cone=180.0),
    # night 2: the TV is on - behind the frame of the living room's door to the entrance
    dict(id="s_tv_doorway", night=2, when="tv_on", rooms=("living",), level=0, cover=("jamb",),
         names=("jamb:ent_living", "jamb:kitchen_living"), dist=(2.5, 9.0), pose="half", near=2.2, cone=180.0),
    # night 3: on the way to the Pruitts', between the trees across their yard
    dict(id="s_pruitt_trees", night=3, region=(8.0, 47.0, 30.0, 62.0), level=0, cover=("trunk",),
         dist=(10.0, 28.0), pose="peek", near=8.0, cone=180.0),
    # night 3: back from the Pruitts' - a shape in the attic window, beside the frame
    dict(id="s_attic_window", night=3, when="back_from_pruitts", region=(2.0, 20.0, 20.0, 45.0), level=0,
         cover=("window",), names=("window:attic",), cover_level=2, dist=(4.0, 32.0), pose="half",
         near=0.0, cone=180.0, keep=("attic",)),
    # night 4: the storm - out past the sunroom windows; the lightning shows him
    dict(id="s_sunroom_storm", night=4, when="storm", rooms=("sunroom",), level=0, cover=("trunk", "corner"),
         dist=(8.0, 24.0), pose="half", near=5.0, cone=180.0),
    # night 4: at the top of the stairs, looking down at the hall (the floor's edge hides his legs)
    dict(id="s_stair_top", night=4, rooms=("mainhall",), level=0, cover=("stairtop",), cover_level=1,
         dist=(2.5, 9.0), pose="half", near=2.5, cone=180.0),
    # night 5: the drive home from town - at the edge of the headlights, then behind a trunk
    dict(id="s_drive_home", night=5, when="driving", region=(-200.0, 38.0, 0.0, 56.0), level=0,
         cover=("trunk",), dist=(14.0, 40.0), pose="half", near=0.0, cone=32.0, lean_in_view=True,
         duck=(0.5, 0.9), max=3, cooldown=(8.0, 15.0)),
    # night 5: on a camera you are watching, in a room you are not in (he walks in, looks at the lens)
    dict(id="s_feed", night=5, viewer="camera", cover=("jamb", "dark"), dist=(2.5, 9.0), pose="stand",
         near=3.0, cone=40.0, duck=(2.5, 3.5), max=3, cooldown=(20.0, 40.0), life=40.0),
    # night 6: a handprint outside the misted bathroom window, left by him while nobody could see
    dict(id="s_handprint", night=6, viewer="mark", cooldown=(30.0, 30.0),
         mark=dict(room="bathroom", level=1, pos=(-0.03, 4.62, 12.05), yaw=math.pi / 2,
                   stand=(-0.45, 12.05), stay=3.0, range=3.5)),
    # the finale: driving out - beside the road at the edge of the headlights
    dict(id="s_escape_road", night=FINALE, when="driving", region=(0.0, 38.0, 200.0, 56.0), level=0,
         cover=("trunk",), dist=(14.0, 40.0), pose="half", near=0.0, cone=32.0, lean_in_view=True,
         duck=(0.5, 0.9), max=3, cooldown=(8.0, 15.0)),
]
STALKER_PER_NIGHT = 3      # the most times he shows himself in one night

# ------------------------------------------------------------------ cameras
# pos: (x, y above the floor, z); yaw: 0 = +x, 90 = +z (degrees); pitch: down is negative
MOUNTS = [
    dict(id="hall", name="HALLWAY", room="mainhall", pos=(12.72, 2.3, 10.72), yaw=-118.0, pitch=-16.0),
    dict(id="kitchen", name="KITCHEN", room="kitchen", pos=(6.72, 2.3, 8.72), yaw=-140.0, pitch=-18.0),
    dict(id="upstairs", name="UPSTAIRS", room="uphall", pos=(7.3, 2.3, 3.3), yaw=52.0, pitch=-15.0),
    dict(id="foyer", name="FOYER", room="entrance", pos=(7.3, 2.3, 15.7), yaw=-38.0, pitch=-16.0),
    dict(id="living", name="LIVING ROOM", room="living", pos=(6.7, 2.3, 15.7), yaw=-140.0, pitch=-16.0),
    dict(id="guest", name="GUEST ROOM", room="guest", pos=(6.72, 2.3, 8.72), yaw=-138.0, pitch=-20.0),
]

# Night 5, 3:12 AM, while you sleep: ONE walk through the house (game/stalker.record logs it at 10 Hz;
# game/cameras.py cuts each camera's clip from that one log, so every clip shows the same man at the
# same time). Waypoints: (x, z, level, {open: door he opens, wait: seconds, face: degrees}); the route
# follows real doorways and the stairs: back door -> kitchen -> hall -> stairs -> upstairs hall -> guest
# room door (one step in, watching you sleep) -> back out.
FOOTAGE = dict(
    night=5, start=(3, 12, 0), speed=1.0,
    route=[(-1.6, 7.6, 0), (-0.7, 7.6, 0, {"open": "back", "wait": 1.5}), (1.6, 7.6, 0),
           (4.0, 5.8, 0), (6.3, 4.2, 0, {"open": "main_kitchen", "wait": 1.0}), (7.6, 4.2, 0),
           (9.6, 5.0, 0), (9.6, 10.4, 0), (7.8, 10.5, 0, {"wait": 1.0}), (7.8, 5.2, 1), (7.8, 4.4, 1),
           (7.5, 4.2, 1, {"open": "up_guest", "wait": 1.0}), (5.8, 4.6, 1, {"wait": 7.0, "face": -90.0}),
           (7.6, 4.3, 1), (9.4, 4.4, 1, {"wait": 1.0})],
    sleeper=dict(room="guest", level=1, foot=(1.4, 3.82, 5.3), yaw=0.0),   # you, asleep in the guest bed
)
CLIPS = FOOTAGE            # (the name game/cameras.py and the tests use)

# ------------------------------------------------------------------ the storm (night 4)
# shutters you close: hotspot id -> plank panel (centre, size) outside the window
SHUTTERS = {
    "shutter:living": ((-0.08, 1.5, 11.2), (0.04, 1.3, 1.3)),
    "shutter:kitchen": ((-0.08, 1.58, 4.8), (0.04, 1.1, 1.1)),
    "shutter:dining": ((16.6, 1.5, 16.08), (1.7, 1.3, 0.04)),
}
SHUTTER_ROOMS = {"shutter:living": "living", "shutter:kitchen": "kitchen", "shutter:dining": "dining"}

# the cat's bowls (x, z, level) and where she sleeps when it is calm
BOWLS = (5.7, 8.35, 0)
CAT_HOME = (3.2, 5.0, 0)

# the Pruitts' porch (night 3): where Mrs. Pruitt stands when she opens the door
PRUITT = (18.2, 58.45, math.pi)          # x, z, yaw (facing the road)

# the tree down across the road on night 6 (west of the driveway): x, z, length
FALLEN_TREE = (-6.0, 46.0, 11.0)
