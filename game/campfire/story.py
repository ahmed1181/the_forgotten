"""THE LAST CAMPFIRE - the script: one generator per segment (EPISODE3_STORY_BIBLE.md).

Each segment sets its own scene up from nothing, so any of them can be started cold (a checkpoint, F6, a
test). It yields what it waits for (seconds, a function, None = one frame) and returns the next segment's
id. All the words are in game/episodes/campfire_dialogue.py.
"""
import math

import numpy as np

from .. import config as C  # noqa: F401  (kept: segments may need the UI size)
from ..episodes import campfire_dialogue as S
from . import layout as L
from .activities import Canoe, Drive, Fishing

NIGHT_START = 21 * 60                # night 5: minutes of the clock
DAWN_AT = 520                        # game minutes after 21:00 (05:40)
FIRST_LIGHT = 490
DAD_AT = 240                         # 01:00
LOW_AT = 420                         # 04:00
CLOCK_RATE = 1.3                     # game minutes per second
LOG_MINUTES = 50.0                   # how long one log keeps the fire going
HUNT_TIME = 240.0                    # seconds to reach the boathouse on night 4


# ------------------------------------------------------------------ building blocks
def say(ep, key):
    ep.dialog(S.SCENES[key])
    yield lambda: ep.quiet


def use(ep, iid, pos, **kw):
    ep.add(iid, pos, **kw)
    yield lambda: iid in ep.used


def reach(ep, x, z, r=5.0):
    ep.goal = (x, z, r)
    yield lambda: ep.player.distance(x, z) < r
    ep.goal = None


def ask(ep, key):
    ep.ask(key)
    yield lambda: ep.answer is not None
    return ep.answer


def page(ep, key, prompt="Close"):
    ep.show_page(key, prompt)
    yield lambda: ep.mode != "page"


def fade_out(ep, pause=0.5):
    ep.fade_target = 1.0
    yield lambda: ep.fade > 0.99
    yield pause


def fade_in(ep):
    ep.fade_target = 0.0
    yield lambda: ep.fade < 0.3


def spot(ep, name):
    return ep.world.level.spots[name]


def person(npc, h=1.45):
    return lambda: (npc.x, npc.y + h, npc.z)


def at_camp(ep, dx=2.5, dz=-4.5):
    """You, standing at site 9, looking at the fire."""
    ep.player.place(L.CAMP[0] + dx, L.CAMP[1] + dz)
    ep.player.face(*L.FIRE)
    ep.player.pitch = -6.0


def to_bed(ep):
    """Lying in your tent, looking out through the door."""
    x, z, yaw = L.TENT_LEAH
    p = ep.player
    p.place(x - math.sin(yaw) * 0.75, z - math.cos(yaw) * 0.75)
    p.face(x + math.sin(yaw) * 3.0, z + math.cos(yaw) * 3.0)
    p.pitch = 8.0
    p.frozen = True
    ep.control = "lie"


def out_of_bed(ep):
    x, z, yaw = L.TENT_LEAH
    ep.stand()
    ep.player.place(x + math.sin(yaw) * 2.2, z + math.cos(yaw) * 2.2)
    ep.player.pitch = -4.0


def in_cabin(ep, desk=True):
    """You, inside the host cabin, by the desk."""
    x, y, z = spot(ep, "register")
    ep.player.place(x - 1.1, z)
    ep.player.face(x, z)
    ep.player.pitch = -28.0
    ep.door_target = ep.door_open = 1.0


def sign(ep, key, line=None, prompt="Sign"):
    """The register on the desk: [E], the page, the pen."""
    ep.obj = ep.obj or "register"
    yield from use(ep, "register", spot(ep, "register"), prompt="Sign the register", reach=2.4, cone=34)
    yield from page(ep, key, prompt)
    ep.sound("pen_scratch", 0.9)
    if line:
        yield from say(ep, line)


def evening_register(ep, key, line):
    """Walk up to the cabin in a fade, sign, and the night moves on."""
    yield from fade_out(ep)
    ep.points.clear()
    ep.stand()
    ep.obj = "register"
    for n in (ep.omar, ep.tessa):
        n.visible = False
    in_cabin(ep)
    ep.player.place(spot(ep, "register")[0] - 2.2, spot(ep, "register")[2])
    ep.player.face(*spot(ep, "register")[::2])
    yield from fade_in(ep)
    yield from sign(ep, key, line)
    yield from fade_out(ep, 0.8)


def climb(ep, up=True):
    """The tower's stairs (a fade: five flights are five flights)."""
    yield from fade_out(ep, 0.2)
    for i in range(4):
        ep.sound("step_stairs", 0.6)
        yield 0.35
    x, y, z = spot(ep, "tower_hatch" if up else "tower_base")
    if up:
        ep.player.place(x - 0.9, z + 0.2, y=y)
        ep.player.face(*spot(ep, "tower_rail")[::2])
        for n, (dx, dz) in ((ep.omar, (0.9, -1.6)), (ep.tessa, (1.7, 0.4))):
            if n.visible:
                n.place(L.TOWER[0] + dx, L.TOWER[1] + dz, 1.2, y=ep.world.level.tower_top)
    else:
        ep.player.place(x, z - 2.4)
        ep.player.face(L.TOWER_TRAIL[-2][0], L.TOWER_TRAIL[-2][1])
        for n, dx in ((ep.omar, -1.6), (ep.tessa, 1.8)):
            if n.visible:
                n.place(x + dx, z - 3.0)
    yield from fade_in(ep)


def seat_friends(ep, tessa_out=False):
    ep.stand_by_fire(ep.omar, L.SEAT_W)
    if tessa_out:                                             # at the edge of the dark, off the logs
        x, z = L.CAMP[0] + 7.2, L.CAMP[1] + 2.0
        ep.tessa.place(x, z, math.atan2(L.FIRE[0] - x, L.FIRE[1] - z), clip="crouch_idle")
    else:
        ep.stand_by_fire(ep.tessa, L.SEAT_E)


def follow(ep, *npcs):
    for i, n in enumerate(npcs):
        n.visible = True
        n.follow_player(ep.player, 2.4 + 0.9 * i)


def camp_night(ep, fire=1.0, name="night"):
    ep.set_sky(name)
    ep.light_fire(fire)
    ep.fire_logs = 2
    ep.tent_doors.update(omar=1.0, tessa=1.0, leah=1.0)


def look_at_dock(ep):
    ep.goal = (L.DOCK[0] + 1.0, L.DOCK_Z, 7.0)


# ================================================================== SEGMENT 1
def seg_1(ep):
    p = ep.player
    ep.set_sky("sunset")
    ep.tent_up.update(omar=0.0, tessa=0.0, leah=0.0)
    ep.pryce.stand(*L.PRYCE_PORCH, face=(L.LOT[0], L.LOT[1]))
    ep.rifle = True
    ep.sound("car_door", 0.8)                                 # you have just parked
    ep.car_at = (L.CAR[0], ep.world.ground_y(*L.CAR[:2]), L.CAR[1], L.CAR[2])
    p.place(L.START[0], L.START[1])
    p.face(*L.CABIN)
    ep.omar.place(*L.OMAR_ARRIVE)
    ep.tessa.place(*L.TESSA_ARRIVE)
    follow(ep, ep.omar, ep.tessa)
    yield from fade_in(ep)
    ep.set_sky("dusk", 150.0)
    ep.obj = "checkin"
    ep.tip("move")
    ep.barks("1.arrive")
    ep.add("notice", spot(ep, "notice"), lambda: ep.show_page("note_camp"), reach=2.8, keep=True)
    ep.add("sign", spot(ep, "sign"), lambda: ep.say("LAKE WREN CAMPGROUND  -  FINAL SEASON  -  THANK YOU FOR 100 YEARS", 5.0),
           reach=4.0, cone=24, keep=True)
    yield from use(ep, "pryce", person(ep.pryce), reach=4.0)
    ep.pryce.face_target = (p.x, p.z)
    yield from say(ep, "1.greet")
    ep.obj = "sign"
    ep.door_target = 1.0
    ep.sound("creak", 0.5)
    ep.add("corner", (L.CABIN[0] + 3.3, spot(ep, "register")[1] + 0.5, L.CABIN[1] + 2.1), prompt="Look behind the calendar",
           fn=lambda: ep.bark_lines(S.SCENES["1.photo_corner"]), reach=2.4, cone=16)
    yield from sign(ep, "page_night1")
    ep.pryce.place(L.CABIN[0] + 0.6, L.CABIN[1] + 1.4, 1.57)
    ep.pryce.face_target = (p.x, p.z)
    yield from say(ep, "1.signed")
    ep.pryce.walk_to([(spot(ep, "cabin_door")[0], L.CABIN[1] + 2.0), (spot(ep, "cabin_door")[0], L.CABIN[1] + 3.4), L.PRYCE_PORCH])
    ep.obj = "site"
    yield from reach(ep, *L.CAMP, 12.0)
    ep.pryce.hide()
    ep.remove("corner", "notice", "sign")
    yield from say(ep, "1.site")
    # ---- the tents
    ep.obj = "tents"
    ep.counters = [("Tents", 0, 2)]
    ep.tip("hold")
    ep.tent_up["tessa"] = 1.0                                 # Tessa's is already up
    ep.omar.walk([(L.TENT_OMAR[0] + 1.6, L.TENT_OMAR[1] - 0.6)])
    ep.tessa.walk([(L.CAMP[0] + 3.0, L.CAMP[1] + 1.0)])
    x, z, yaw = L.TENT_LEAH
    cy = ep.world.level.camp_y
    ep.add("tentA", (x, cy + 0.5, z), _pitch(ep, "leah"), reach=3.4, hold=1.6, cone=38)
    x, z, yaw = L.TENT_OMAR

    def collapse():
        ep.tent_up["omar"] = 0.9
        ep.sound("tent_rustle", 0.9)
        ep.after_collapse = ep.t
    ep.add("tentB", (x, cy + 0.5, z), collapse, reach=3.4, hold=1.4, cone=38)
    yield lambda: "tentB" in ep.used
    yield 0.6
    ep.tent_up["omar"] = 0.15                                 # it comes down again
    ep.sound("tent_rustle", 1.0)
    yield from say(ep, "1.tent_broken")
    ep.add("tentB", (x, cy + 0.5, z), _pitch(ep, "omar"), prompt="Pitch it again", reach=3.4, hold=1.4, cone=38)
    yield lambda: ep.tent_up["omar"] >= 1.0 and ep.tent_up["leah"] >= 1.0
    # ---- branches
    yield from gather(ep, L.BRANCHES_NEEDED, barks=True)
    ep.obj = "light"
    yield from use(ep, "fire", ep.world.fire, reach=3.0)
    ep.sound("match_strike", 0.8)
    ep.light_fire(1.0, 0.12)
    ep.sound("fire_ignite", 0.8)
    yield 2.5
    ep.obj = "sit"
    x, z, _ = L.SEAT_N
    yield from use(ep, "seat", (x, cy + 0.35, z), reach=2.8, cone=34)
    ep.sit()
    seat_friends(ep)
    ep.set_sky("night", 45.0)
    ep.music = "mus_cozy"
    yield from say(ep, "1.dinner")
    ep.flash_white = 0.9
    ep.sound("camera_shutter", 0.9)
    yield 0.8
    yield from say(ep, "1.dinner2")
    yield from fade_out(ep, 0.6)
    ep.set_sky("night")
    yield from fade_in(ep)
    ep.music = None
    yield from say(ep, "1.swim")
    return "1b"


def _pitch(ep, name):
    def done():
        ep.tent_up[name] = 1.0
        ep.sound("tent_rustle", 0.8)
        have = sum(1 for n in ("omar", "leah") if ep.tent_up[n] >= 1.0)
        ep.counters = [("Tents", have, 2)]
    return done


def gather(ep, need, barks=False):
    """Dry branches n/need at the edge of the trees; the wet ones do not count."""
    ep.obj = "branches"
    got = [0]
    ep.counters = [("Dry branches", 0, need)]
    ep.sticks = list(L.STICKS)
    ep.wet_sticks = list(L.WET_STICKS)

    def pick(pos):
        def fn():
            ep.sticks.remove(pos)
            got[0] += 1
            ep.sound("twig_snap", 0.4)
            ep.counters = [("Dry branches", got[0], need)]
            if barks and got[0] == need // 2:
                ep.barks("1.half")
        return fn

    def wet(pos):
        def fn():
            ep.wet_sticks.remove(pos)
            ep.sound("step_mud", 0.5)
            if barks:
                ep.barks("1.wet")
        return fn
    for i, pos in enumerate(ep.sticks):
        ep.add(f"stick{i}", (pos[0], ep.world.ground_y(*pos) + 0.05, pos[1]), pick(pos), reach=2.5, cone=18)
    for i, pos in enumerate(ep.wet_sticks):
        ep.add(f"wet{i}", (pos[0], ep.world.ground_y(*pos) + 0.05, pos[1]), wet(pos), reach=2.5, cone=18)
    yield lambda: got[0] >= need
    for k in [k for k in ep.points if k.startswith(("stick", "wet"))]:
        del ep.points[k]
    ep.sticks, ep.wet_sticks = [], []
    ep.counters = []


def seg_1b(ep):
    """The night swim."""
    p = ep.player
    ex, ez = L.DOCK_END
    camp_night(ep)
    p.place(ex - 0.7, ez)
    p.face(ex + 6.0, ez)
    p.pitch = -24.0
    ep.light = "flash"
    ep.omar.place(ex + 3.0, ez + 1.6, -1.9, clip="idle", y=-1.22)
    ep.tessa.place(ex + 4.0, ez - 1.2, -1.4, clip="idle", y=-1.22)
    ep.omar.fx = ep.tessa.fx = (0.8, 0.0, 0.0)
    ep.obj = "shine"
    ep.tip("flash")
    yield from fade_in(ep)
    ep.sound("splash", 0.9)
    ep.barks("1.cold")
    yield lambda: not ep.bark_q and ep.bark is None
    yield 1.0
    ep.light_dead = 2.4                                       # the battery
    ep.sound("flashlight_click", 0.9)
    ep.sound("splash", 0.45)
    ep.tessa.visible = False
    ep.omar.place(ex + 3.0, ez + 1.6, 1.2, y=-1.22)           # turned away
    yield 2.6
    ep.sound("flashlight_click", 0.6)
    ep.light = "flash"
    ep.barks("1.where")
    yield lambda: not ep.bark_q and ep.bark is None
    yield 3.5                                                 # nothing
    ep.tessa.place(ex + 2.3, ez - 0.2, -math.pi / 2, clip="idle", y=-1.02)
    ep.tessa.fx = (1.0, 0.0, 0.0)
    ep.sound("splash_small", 0.5)
    t0 = ep.t
    yield lambda: p.view_angle(ep.tessa.x, ep.tessa.z) < 16.0 or ep.t - t0 > 6.0
    yield 1.3
    yield from say(ep, "1.surface")
    ep.tessa.place(ex - 2.0, ez + 0.6, 0.0)
    ep.omar.place(ex - 2.6, ez - 0.7, 0.0)
    ep.omar.clip = "terrified"

    def face():                                               # shine the light on Omar: he saw something
        if "OMAR_FACE" not in ep.flags and ep.light == "flash" and p.view_angle(ep.omar.x, ep.omar.z) < 9.0 \
                and p.distance(ep.omar.x, ep.omar.z) < 7.0:
            ep.flags.add("OMAR_FACE")
            ep.barks("1.omar_face")
    ep.tick = lambda dt: face()
    ep.obj = "register10"
    ep.clock = "21:40"
    yield from reach(ep, L.DOCK[0] - 1.0, L.DOCK_Z, 4.0)
    yield from fade_out(ep)
    ep.tick = None
    ep.omar.visible = ep.tessa.visible = False
    ep.clock = ""
    dx, _, dz = spot(ep, "cabin_door")
    p.place(dx, dz + 3.4)
    p.face(dx, dz)
    ep.door_target = 1.0
    yield from fade_in(ep)
    yield from sign(ep, "page_night1", "1.register")
    yield from fade_out(ep)
    to_bed(ep)
    ep.tent_doors["leah"] = 0.4
    ep.props["photo"] = ("kit:page:photo_omar", p.x + 0.25, ep.world.level.camp_y + 0.14, p.z + 0.1, 0.4, 0.4, (0.05, 0.05, 0.05), -1.5)
    ep.fire_target = 0.6
    yield from fade_in(ep)
    ep.keep_page("photo_omar")
    yield from say(ep, "1.bed")
    yield from fade_out(ep, 1.0)
    return "2"


# ================================================================== SEGMENT 2
def seg_2(ep):
    p = ep.player
    ep.set_sky("morning")
    out_of_bed(ep)
    fx, fz = L.FIRE
    x, z = fx + 1.9, fz - 0.3
    ep.tessa.place(x, z, math.atan2(x - fx, z - fz), clip="sit")       # her back to the ashes
    ep.omar.place(L.TENT_OMAR[0] + 1.4, L.TENT_OMAR[1] + 1.6, 1.0)
    ep.omar.visible = False
    yield from fade_in(ep)
    ep.obj = "tessa"
    yield from use(ep, "tessa", person(ep.tessa, 0.9), reach=3.2)
    ep.omar.visible = True
    ep.omar.walk([(fx - 1.8, fz - 1.6)])
    yield from say(ep, "2.morning")
    ep.wrong(1)
    # ---- fish
    ep.music = "mus_cozy"
    ep.obj = "fish"
    ex, ez = L.DOCK_END
    ep.omar.walk([(L.CAMP[0] + 4, L.CAMP[1] + 6), (L.DOCK[0], L.DOCK_Z), (ex - 2.4, ez + 1.0)], 2.4)
    ep.tessa.walk([(L.CAMP[0] + 5, L.CAMP[1] + 5), (L.DOCK[0] + 2, L.DOCK_Z), (ex - 4.0, ez - 0.4)], 2.0)
    yield from reach(ep, ex, ez, 6.0)
    ep.omar.place(ex - 1.2, ez + 1.6, 1.57)
    ep.tessa.place(ex - 3.4, ez + 1.0, 1.2)
    ep.barks("2.fishing")
    fish = ep.activity = Fishing(ep)
    ep.counters = [("Fish", 0, 2)]
    ep.tip("fish", 12.0)

    def press():
        n = fish.caught
        fish.press()
        if fish.caught > n:
            ep.counters = [("Fish", fish.caught, 2)]
            x, y, z = spot(ep, "fish")
            ep.props[f"fish{fish.caught}"] = ("kit:fish_a" if fish.caught == 1 else "kit:fish_b", ex - 1.6, L.DOCK_Y + 0.04, ez - 1.2 + 0.3 * fish.caught, 0.6, 1.0)
            if fish.caught == 1:
                ep.barks("2.fish_bark")
    x, y, z = spot(ep, "fish")
    ep.add("fish", (x + 1.5, y - 0.3, z), press, reach=4.2, cone=50, keep=True)

    def prompt():
        if "fish" in ep.points:
            ep.points["fish"].prompt = fish.prompt
    ep.tick = lambda dt: prompt()
    yield lambda: fish.done
    ep.tick, ep.activity, ep.counters = None, None, []
    ep.remove("fish")
    yield 1.0
    # ---- the photograph
    ep.obj = "photo"
    yield from say(ep, "2.photo")
    ep.omar.place(ex - 3.4, ez + 0.55, -1.57)
    ep.tessa.place(ex - 3.4, ez - 0.45, -1.57)
    p.place(ex - 6.6, ez)
    p.face(ex - 3.4, ez)
    p.pitch = -2.0
    ep.omar.face = ep.tessa.face = (p.x, p.z)
    ep.held = ("kit:camera", 0.2, 0.24, 0.5, 0.8, None, 0.2, 0.0)
    yield from use(ep, "photo", lambda: (ep.tessa.x, ep.tessa.y + 1.3, (ep.tessa.z + ep.omar.z) / 2), prompt="Take the picture", reach=9.0, cone=16)
    ep.held = None
    ep.capture = "photo_day1"
    yield 0.15
    ep.flash_white = 1.0
    ep.sound("camera_shutter", 1.0)
    yield 2.2
    yield from page(ep, "photo_day1")
    yield from say(ep, "2.photo_look")
    keep = yield from ask(ep, "2.keep")
    if keep == 0:
        ep.flags.add("PHOTO_KEPT")
    else:
        ep.notes = [k for k in ep.notes if k != "photo_day1"]
    ep.wrong(2)
    ep.music = None
    # ---- the canoe
    ep.obj = "canoe"
    ep.omar.follow = None
    x, y, z = spot(ep, "canoe")
    cx, cz = L.CANOE_SPOT
    yield from use(ep, "canoe", (cx, 0.4, cz), reach=3.6, cone=38, glow=("model", "kit:canoe", cx, 0.03, cz, math.pi / 2, 1.0))
    yield from fade_out(ep, 0.2)
    ep.sound("splash_small", 0.6)
    ep.activity = Canoe(ep, cx, cz + 2.8, math.pi / 2, L.CANOE_LAND, 7.0)
    ep.tessa.place(cx, cz, 0.0, clip="sit", y=-0.12)
    ep.omar.place(ex - 1.2, ez + 1.6, 1.2)
    yield from fade_in(ep)
    ep.tip("canoe")
    yield lambda: ep.activity.left < ep.activity.far * 0.65
    ep.barks("2.canoe")
    ep.wrong(3)
    yield lambda: ep.activity.done
    yield from fade_out(ep, 0.2)
    ep.activity = None
    lx, lz = L.CANOE_LAND
    ep.canoe_at = (lx - 2.6, lz, 0.5)
    p.place(lx + 1.8, lz)
    p.face(*L.ISLAND)
    ep.tessa.place(lx + 3.2, lz + 1.2)
    follow(ep, ep.tessa)
    yield from fade_in(ep)
    ep.obj = "carving"
    tx, tz = L.CARVED_TREE
    yield from use(ep, "carving", spot(ep, "carving"), prompt="Look at the carvings", reach=2.8, cone=34)
    ep.tessa.place(tx - 1.4, tz - 1.6, math.atan2(L.CAMP[0] - tx, L.CAMP[1] - tz))     # looking at the water
    yield from say(ep, "2.island")
    ep.obj = "paddleback"
    yield from use(ep, "canoe", (lx - 1.6, 0.4, lz), reach=3.6, cone=38, glow=("model", "kit:canoe", lx - 2.6, 0.03, lz, 0.5, 1.0))
    yield from fade_out(ep, 0.6)
    return "2b"


def seg_2b(ep):
    """Day 1: the fire tower, Pryce on the trail, s'mores."""
    p = ep.player
    ep.set_sky("day")
    at_camp(ep, -1.0, 8.0)
    p.face(*L.TOWER_TRAIL[1])
    follow(ep, ep.omar, ep.tessa)
    ep.omar.place(p.x + 1.5, p.z - 1.0)
    ep.tessa.place(p.x + 2.0, p.z - 2.5)
    follow(ep, ep.omar, ep.tessa)
    ep.canoe_at = (L.CANOE_SPOT[0], L.CANOE_SPOT[1], math.pi / 2)
    yield from fade_in(ep)
    ep.obj = "hike"
    tr = L.TOWER_TRAIL
    ep.trail("deer", [(tr[2][0] + 2.5, tr[2][1] - 1.2), (tr[2][0] - 5.0, tr[2][1] + 7.0)], "deer", 0.5)
    yield from say(ep, "2.sign")
    gx, gz = tr[2][0] + 0.5, tr[2][1] + 1.2

    def deer():
        ep.bark_lines(S.SCENES["2.deer"])
        ep.tip("tracks", 7.0)
    ep.add("tracks", (gx, ep.world.ground_y(gx, gz) + 0.05, gz), deer, prompt="Look closer at the tracks", reach=3.4, cone=30)
    bx, by, bz = spot(ep, "tower_base")
    yield from use(ep, "climb", (bx, by, bz), prompt="Climb the tower", reach=3.6, cone=45)
    ep.remove("tracks")
    yield from climb(ep)
    ep.obj = "view"
    ep.add("shelf", spot(ep, "tower_registers"), lambda: ep.bark_lines(S.SCENES["2.registers_locked"]), prompt="The old registers", reach=2.2)
    ep.add("radio", spot(ep, "tower_radio"), lambda: (ep.sound("radio_static", 0.4), ep.bark_lines(S.SCENES["2.radio_ok"])),
           prompt="The ranger radio", reach=2.2)
    rx, ry, rz = spot(ep, "tower_rail")
    ep.omar.face = ep.tessa.face = L.LAKE_C
    yield from use(ep, "rail", (rx + 1.0, ry, rz), prompt="Look out over the lake", reach=3.4, cone=40)
    p.face(*L.LAKE_C)
    p.pitch = -6.0
    yield from say(ep, "2.tower")
    ep.obj = "down"
    ep.remove("shelf", "radio")
    yield from use(ep, "climb", spot(ep, "tower_hatch"), prompt="Climb down", reach=3.0, cone=45)
    yield from climb(ep, False)
    follow(ep, ep.omar, ep.tessa)
    ep.pryce.stand(tr[2][0] + 1.2, tr[2][1] + 0.6, face=L.CAMP)
    yield from reach(ep, ep.pryce.x, ep.pryce.z, 4.5)
    ep.pryce.face_target = (p.x, p.z)
    yield from say(ep, "2.pryce")
    ep.pryce.walk_to([(ep.pryce.x - 12, ep.pryce.z - 16), (ep.pryce.x - 24, ep.pryce.z - 34)], on_arrive=ep.pryce.hide)
    yield 2.0
    yield from say(ep, "2.pryce_gone")
    ep.set_sky("evening", 40.0)
    yield from reach(ep, *L.CAMP, 11.0)
    ep.pryce.hide()
    yield from fade_out(ep)
    ep.light_fire(1.0)
    ep.fire_logs = 2
    ep.set_sky("dusk")
    ep.sit()
    seat_friends(ep, tessa_out=True)
    ep.held = ("kit:marshmallow", 0.2, 0.25, 0.7, 1.0, None, 0.0, -0.1)
    yield from fade_in(ep)
    ep.obj = "evening"
    yield 2.0
    ep.music = "mus_cozy"
    yield from say(ep, "2.evening")
    ep.music = None
    ep.held = None
    ep.wrong(4)
    yield 2.0
    ep.wrong(5)
    yield 2.0
    yield from evening_register(ep, "page_night2", "2.register")
    return "3"


# ================================================================== SEGMENT 3
def seg_3(ep):
    """Night 2: the story, the footprints, the dock."""
    p = ep.player
    camp_night(ep, 1.2)
    ep.sit()
    seat_friends(ep, tessa_out=True)
    pr = ep.pryce
    fx, fz = L.FIRE
    pr.stand(fx + 1.5, fz - 24.0)
    pr.lantern = True
    pr.walk_to([(fx + 1.0, fz - 8.0), (fx + 1.8, fz - 2.6)])
    ep.obj = "story"
    yield from fade_in(ep)
    t0 = ep.t
    yield lambda: pr.state == "stand" or ep.t - t0 > 25.0
    pr.stand(face=L.DOCK_END)
    ep.music = "mus_unease"
    yield from say(ep, "3.story")
    pr.walk_to([(fx + 1.0, fz - 9.0), (fx + 1.5, fz - 30.0)], on_arrive=pr.hide)
    yield 2.5
    yield from say(ep, "3.after")
    yield from fade_out(ep, 1.5)
    # ---- 02:13
    pr.hide()
    ep.omar.visible = ep.tessa.visible = False
    to_bed(ep)
    ep.light_fire(0.35)
    ep.tent_doors.update(omar=0.0, tessa=0.0, leah=0.15)
    ep.clock = "02:13"
    ep.music = "mus_unease"
    ep.obj = "wake"
    for i in range(5):
        ep.sound("drip", 0.7, -0.6 + 0.3 * i)
        yield 0.5
    yield from fade_in(ep)
    ep.cap("drip")
    for i in range(6):
        ep.sound("step_gravel", 0.25 + 0.05 * i, 0.8 - 0.3 * i)
        yield 0.6
    yield from say(ep, "3.wake")
    ep.add("tentdoor", lambda: tuple(ep.eye() + p.front * 1.0), prompt="Unzip the tent", reach=3.0, cone=60, hold=0.8)
    yield lambda: "tentdoor" in ep.used
    ep.sound("zipper", 0.8)
    yield from fade_out(ep, 0.1)
    ep.tent_doors["leah"] = 1.0
    out_of_bed(ep)
    ep.obj = "check"
    tx, tz, yaw = L.TENT_LEAH
    ox, oz, _ = L.TENT_OMAR
    shore = (L.CAMP[0] + 12.5, L.CAMP[1] - 2.0)
    ring = lambda cx, cz: [(cx + 2.3 * math.sin(a), cz + 2.3 * math.cos(a)) for a in np.linspace(0.4, 0.4 + 2 * math.pi, 14)]
    flap = (tx + math.sin(yaw) * 1.6, tz + math.cos(yaw) * 1.6)
    path = [shore] + ring(tx, tz) + ring(ox, oz) + [flap, shore]
    ep.trail("wet", path, "bare", 0.66)
    ep.props["puddle"] = ("kit:wet_patch", flap[0], ep.world.ground_y(*flap) + 0.015, flap[1], 0.0, 0.8)
    cx, cy, cz = spot(ep, "cooler")
    ep.props["cooler"] = ("kit:cooler_open", cx, cy - 0.35, cz, 0.6, 1.0)
    yield from fade_in(ep)
    ep.tip("flash")
    gx, gz = flap[0] + 0.3, flap[1] + 0.4

    def size():
        ep.bark_lines(S.SCENES["3.prints_size"])
        ep.wrong(7)

    def closer():
        ep.dialog(S.SCENES["3.prints"])
        ep.add("prints2", (gx, ep.world.ground_y(gx, gz) + 0.05, gz), size, prompt="Put your foot beside one", reach=2.8, cone=40)
    ep.add("prints", (gx, ep.world.ground_y(gx, gz) + 0.05, gz), closer, prompt="Look closer at the footprints", reach=3.0, cone=40)
    ep.add("cooler", (cx, cy, cz), lambda: ep.dialog(S.SCENES["3.cooler"]), prompt="Look in the cooler", reach=2.8, cone=34)
    yield lambda: "prints" in ep.used and "cooler" in ep.used and ep.quiet
    # ---- the dock: empty ... then not
    ep.remove("prints", "prints2", "cooler")
    ep.obj = "look_dock"
    ex, ez = L.DOCK_END
    ep.goal = (L.DOCK[0] + 1.0, L.DOCK_Z, 4.0)
    yield lambda: p.distance(L.DOCK[0] + 1.0, L.DOCK_Z) < 4.0
    ep.goal = None
    t0 = ep.t
    yield lambda: p.view_angle(ex, ez) < 15.0 or ep.t - t0 > 8.0
    yield 0.9                                                 # nothing there
    t0 = ep.t
    ep.sound("twig_snap", 0.5, p.side_of(*L.CAMP))            # behind you
    yield lambda: p.view_angle(ex, ez) > 75.0 or ep.t - t0 > 7.0
    sx, sz = L.DOCK[0] + 7.0, L.DOCK_Z - 2.4
    ep.tessa.place(sx, sz, math.atan2(p.x - sx, p.z - sz), y=-0.85)
    ep.tessa.fx = (1.0, 0.0, 0.5)
    ep.sound("drip", 0.6, p.side_of(ep.tessa.x, ep.tessa.z))
    t0 = ep.t
    yield lambda: p.view_angle(ep.tessa.x, ep.tessa.z) < 18.0 or ep.t - t0 > 12.0
    p.face(ep.tessa.x, ep.tessa.z, 0.6)
    ep.light, ep.light_dead = "flash", 0.0
    ep.scare()
    ep.sound("splash_small", 0.4)
    yield ep.scare_hold
    yield from say(ep, "3.lake")
    ep.wrong(6)
    yield from fade_out(ep, 0.1)
    ep.tessa.place(p.x + p.flat_front[0] * 1.6, p.z + p.flat_front[2] * 1.6, math.radians(180.0 - p.yaw) + math.pi)
    yield from fade_in(ep)
    yield from say(ep, "3.lake2")
    yield from fade_out(ep, 1.0)
    return "4"


# ================================================================== SEGMENT 4
def seg_4(ep):
    p = ep.player
    ep.set_sky("grey")
    out_of_bed(ep)
    ep.stand_by_fire(ep.omar, L.SEAT_W)
    yield from fade_in(ep)
    ep.obj = "omar"
    yield from use(ep, "omar", person(ep.omar, 0.9), reach=3.2)
    yield from say(ep, "4.morning")
    ep.obj = "town"
    yield from fade_out(ep)
    cx, _, cz, cyaw = ep.car_at
    p.place(L.LOT[0] + 1.5, L.LOT[1] - 3.0)
    p.face(cx, cz)
    ep.omar.place(cx + 2.6, cz - 2.2)
    ep.omar.face = (cx, cz)
    yield from fade_in(ep)
    yield from use(ep, "car", (cx, ep.world.ground_y(cx, cz) + 0.9, cz), prompt="Start the car", reach=3.8, cone=40)
    ep.sound("engine_fail", 0.9)
    ep.cap("click")
    yield 1.6
    ep.sound("engine_fail", 0.8)
    yield 1.2
    ep.tessa.place(cx + 3.6, cz - 1.0)
    ep.tessa.face = (cx, cz)
    ep.held = None
    f = (math.sin(cyaw), math.cos(cyaw))
    ep.props["engine"] = ("kit:engine", cx + f[0] * 1.35, ep.car_at[1] + 0.66, cz + f[1] * 1.35, cyaw, 0.95)
    yield from say(ep, "4.car")
    # ---- the phone
    ep.obj = "phone"
    ep.door_target = 1.0
    follow(ep, ep.omar, ep.tessa)
    ep.add("wire", spot(ep, "wire"), lambda: ep.bark_lines([("", "The line hangs loose. A clean cut.")]), prompt="Look at the wire", reach=3.0)
    ep.add("shed", spot(ep, "shed"), lambda: (ep.sound("chain_rattle", 0.7), ep.bark_lines(S.SCENES["4.shed"])), prompt="The shed", reach=2.8)
    ep.add("notice", spot(ep, "notice"), lambda: ep.show_page("note_camp"), reach=2.8, keep=True)
    yield from use(ep, "phone", spot(ep, "phone"), prompt="Pick up the phone", reach=2.4, cone=34)
    ep.sound("latch", 0.6)
    yield from say(ep, "4.phone")
    ep.remove("wire", "shed", "notice")
    yield from fade_out(ep)
    # ---- up to the tower, in the rain
    ep.flags.add("RADIO_SMASHED")
    ep.tessa.visible = False
    ep.set_sky("rain")
    at_camp(ep, -1.0, 11.0)
    p.face(*L.TOWER_TRAIL[2])
    ep.omar.place(p.x + 1.4, p.z - 1.2)
    follow(ep, ep.omar)
    ep.obj = "radio"
    yield from fade_in(ep)
    bx, by, bz = spot(ep, "tower_base")
    ep.add("climb", (bx, by, bz), prompt="Climb the tower", reach=3.6, cone=45)
    yield lambda: p.distance(*L.TOWER_TRAIL[2]) < 9.0 or "climb" in ep.used
    ep.bark_lines(S.SCENES["4.weird"])
    yield lambda: "climb" in ep.used
    yield from climb(ep)
    yield from use(ep, "radio", spot(ep, "tower_radio"), prompt="The radio", reach=2.6, cone=34)
    yield from say(ep, "4.radio")
    ep.obj = "registers"
    yield from use(ep, "shelf", spot(ep, "tower_registers"), prompt="Read the old registers", reach=2.6, cone=34)
    read = set()
    while len(read) < 2 and 2 not in read:
        i = yield from ask(ep, "4.read")
        if i not in read:
            read.add(i)
            yield from page(ep, ("page_1891", "page_1986", "page_2012")[i])
        yield None
    # ---- the trapdoor
    hx, hy, hz = spot(ep, "tower_hatch")
    ep.sound("door_slam", 1.0, p.side_of(hx, hz))
    ep.pryce.place(hx, hz, 0.0)
    ep.pryce.y = ep.world.level.tower_top - 0.55              # head and rifle over the edge
    ep.rifle = True
    ep.pryce.face_target = (p.x, p.z)
    p.face(hx, hz)
    p.pitch = -8.0
    ep.scare()
    yield ep.scare_hold
    ep.pryce.y = ep.world.level.tower_top
    yield from say(ep, "4.trapdoor")
    ep.pryce.hide()
    ep.rifle = False
    for k in ("page_1986", "page_2012"):
        ep.keep_page(k)
    if 2 not in read:
        yield from page(ep, "page_2012")
    yield from say(ep, "4.family")
    yield from fade_out(ep)
    return "4b"


def seg_4b(ep):
    p = ep.player
    ep.flags.add("RADIO_SMASHED")
    ep.set_sky("rain")
    ep.set_sky("storm", 60.0)
    at_camp(ep, -2.0, 12.0)
    ep.light_fire(0.22)
    ep.stand_by_fire(ep.tessa, L.SEAT_E)
    ep.omar.place(p.x + 1.4, p.z + 1.0)
    follow(ep, ep.omar)
    ep.obj = "camp"
    yield from fade_in(ep)
    yield from reach(ep, *L.FIRE, 5.5)
    yield from say(ep, "4.lowfire")
    ep.obj = "road"
    i = yield from ask(ep, "4.road")
    yield from say(ep, "4.road_yes" if i == 0 else "4.road_no")
    yield from fade_out(ep)
    ep.set_sky("storm")
    ep.flood = True
    x = L.BRIDGE_X + 42.0
    p.place(x, L.road_z(x))
    bx, by, bz = spot(ep, "bridge")
    p.face(bx, bz)
    ep.tessa.place(x + 2.0, L.road_z(x) + 1.5)
    ep.omar.place(x + 1.5, L.road_z(x) - 1.4)
    follow(ep, ep.omar, ep.tessa)
    yield from fade_in(ep)
    yield from reach(ep, bx, bz, 4.5)
    ep.sound("thunder", 0.8)
    yield from say(ep, "4.bridge")
    yield from evening_register(ep, "page_night3", "4.register")
    return "5"


# ================================================================== SEGMENT 5
def seg_5(ep):
    """Night 3: the search, the walkie, the culvert, the snare."""
    p = ep.player
    camp_night(ep, 0.9)
    ep.flags.add("RADIO_SMASHED")
    to_bed(ep)
    ep.tent_doors.update(omar=1.0, tessa=0.0, leah=0.2)
    ep.tent_lamps["tessa"] = 0.6
    ep.clock = "23:40"
    ep.music = "mus_unease"
    yield from fade_in(ep)
    yield 1.5
    yield from say(ep, "5.note")
    yield from page(ep, "note_omar")
    i = yield from ask(ep, "5.tessa")
    if i == 1:
        yield from say(ep, "5.lie")
        ep.wrong(8)
    else:
        yield from say(ep, "5.tell")
    ep.sound("zipper", 0.8)
    yield from fade_out(ep, 0.2)
    ep.tent_doors["leah"] = 1.0
    ep.tent_lamps["tessa"] = 0.0
    out_of_bed(ep)
    ep.stand_by_fire(ep.tessa, L.SEAT_E)
    p.face(*L.TRAIL[-1])
    ep.light = "flash"
    ep.obj = "findomar"
    yield from fade_in(ep)
    ep.tip("noise", 10.0)
    said = set()

    def walkie():
        d = p.distance(*L.CAMP)
        for key, far in (("5.w1", 18.0), ("5.w2", 42.0)):
            if d > far and key not in said:
                said.add(key)
                ep.barks(key)
                ep.sound("radio_static", 0.4)
    ep.tick = lambda dt: walkie()
    ep.goal = (*L.CULVERT, 45.0)
    yield lambda: p.distance(*L.CAMP) > 20.0
    ep.tessa.visible = False                                  # you are not there to see it
    ep.guest.start(18.0, 0.75)
    # ---- the culvert
    ux, uz = L.CULVERT
    ep.goal = (ux, uz, 16.0)
    yield lambda: p.distance(ux, uz) < 16.0 or p.z < L.CULVERT[1] - 8.0
    ep.goal = None
    if "CULVERT_DONE" not in ep.flags:
        yield from culvert_scare(ep)
    ep.guest.start(40.0, 0.8)
    ep.obj = "findomar"
    # ---- the host cabin
    dx, dy, dz = spot(ep, "cabin_door")
    ep.door_open = ep.door_target = 1.0
    px, pz = dx + 0.9, dz + 0.9
    ep.props["omarphone"] = ("kit:walkie", px, ep.world.ground_y(px, pz) + 0.03, pz, 0.8, 0.8, (0.2, 0.22, 0.25), -1.5)
    ep.add("omarphone", (px, ep.world.ground_y(px, pz) + 0.1, pz), prompt="Omar's phone", reach=2.6, cone=34)
    ep.goal = (dx, dz, 7.0)
    yield lambda: p.distance(dx, dz) < 40.0
    ep.barks("5.w3")
    yield lambda: p.distance(dx, dz) < 7.0 or "omarphone" in ep.used
    ep.goal = None
    yield from say(ep, "5.cabin")
    ep.remove("omarphone")
    ep.props.pop("omarphone", None)
    ep.add("register", spot(ep, "register"), lambda: late_register(ep), prompt="The register", reach=2.4, cone=34)
    yield 1.0
    ep.barks("5.w4")
    yield lambda: not ep.bark_q and ep.bark is None
    i = yield from ask(ep, "5.where")
    if i == 0:
        ep.flags.add("TOLD_WALKIE")
        ep.guest.wait = 0.5
        ep.guest.hear(p.x, p.z, "the walkie")
        ep.bark_lines([("LEAH", "I'm at Pryce's cabin.")])
    elif i == 1:
        ep.guest.hear(*L.CAR[:2], "the walkie")
        ep.bark_lines([("LEAH", "At the car.")])
    # ---- the tracks
    ep.obj = "tracks"
    sx, sz = L.SNARE
    way = [(dx, dz + 2.2), (dx + 6.0, dz + 1.0), (-135.0, -75.0), (-125.0, -95.0), (sx - 3.0, sz + 3.0)]
    ep.trail("omar", way, "shoe", 1.05)
    ep.trail("boots", [(x + 0.8, z + 0.5) for x, z in way], "boot", 0.8)
    gx, gz = dx + 3.0, dz + 1.6
    ep.add("tracks", (gx, ep.world.ground_y(gx, gz) + 0.05, gz), lambda: ep.dialog(S.SCENES["5.phone_prints"]),
           prompt="Look closer at the tracks", reach=3.4, cone=36)
    yield from reach(ep, sx, sz, 4.2)
    # ---- SCARE 4: the snare
    ep.remove("tracks", "register")
    ep.guest.stop()
    f = p.flat_front
    ox, oz = p.x + f[0] * 1.5, p.z + f[2] * 1.5
    ep.omar.place(ox, oz, math.radians(180.0 - p.yaw) + math.pi, clip="terrified", y=ep.world.ground_y(ox, oz) + 1.3)
    ep.omar.flip = True
    ep.props["rope"] = ("kit:hanging_rope", ox, ep.world.ground_y(ox, oz) + 3.2, oz, 0.0, 1.0)
    p.face(ox, oz)
    p.pitch = -2.0
    ep.light = "flash"
    ep.sound("twig_snap", 1.0)
    ep.sound("rope_creak", 0.9)
    ep.scare()
    yield ep.scare_hold
    yield from say(ep, "5.snare")
    ep.obj = "cut"
    yield from use(ep, "rope", lambda: (ox, ep.world.ground_y(ox, oz) + 1.9, oz), prompt="Cut the rope", reach=4.0, hold=1.2, cone=50)
    ep.props.pop("rope", None)
    ep.sound("thump", 0.8)
    ep.omar.place(ox, oz)
    ep.omar.clip = "crouch_idle"
    yield 1.0
    yield from say(ep, "5.free")
    return "5b"


def culvert_scare(ep):
    """SCARE 3: hide in the pipe; the same word from the walkie and from right outside."""
    p = ep.player
    gs = ep.guest
    ep.obj = "hide"
    ep.sound("drip", 0.9, 0.4)
    ep.cap("drip_near")
    ep.say("The dripping is close. There's a drain pipe by the trail.", 5.0)
    x, gy, z, ln = ep.world.level.culvert
    cx, cy, cz = spot(ep, "culvert")
    t0 = ep.t
    ep.add("culvert", (cx, cy, cz), prompt="Crawl in", reach=3.6, cone=45)
    yield lambda: "culvert" in ep.used or ep.t - t0 > 32.0
    ep.remove("culvert")
    ep.flags.add("CULVERT_DONE")
    if "culvert" not in ep.used:                              # you stayed out in the open
        gs.stop()
        gs.start(0.1)
        gs.spawn(p)
        gs.set("chase", "you stayed out")
        gs.target = (p.x, p.z)
        yield 14.0
        return
    gs.stop()
    yield from fade_out(ep, 0.1)
    p.place(x + 0.6, z)
    p.face(x + 10.0, z)
    p.pitch = 0.0
    p.frozen = True
    ep.control, ep.hidden, ep.light = "hide", True, "off"
    ep.hide_eye = (x + 0.5, gy + 0.6, z)
    yield from fade_in(ep)
    ep.tip("breath", 12.0)
    ep.obj = "breath"
    for i in range(4):
        ep.sound("drip", 0.5 + 0.12 * i, 0.5 - 0.15 * i)
        yield 0.9
    held = [0.0, 0.0]

    def breathing(dt):
        held[0] += dt
        if ep.breath:
            held[1] += dt
    ep.tick = breathing
    for i in range(5):
        ep.sound("step_gravel", 0.6, 0.3)
        ep.sound("drip", 1.0, 0.1)
        yield 0.75
    yield 1.6                                                 # silence
    ep.tick = None
    ok = held[1] > held[0] * 0.45
    ep.barks("5.w5")
    ep.sound("radio_static", 0.5)
    yield lambda: ep.bark is not None and "walkie" not in ep.bark[0] or not ep.bark_q and ep.bark is None
    ep.scare()
    ep.sound("hand_slap", 0.9)
    ep.props["hand"] = ("kit:hand_wet", x + ln / 2 + 0.05, gy + 0.35, z + 0.3, math.pi, 1.5, (0.03, 0.04, 0.04))
    yield ep.scare_hold
    ep.props.pop("hand", None)
    for i in range(3):
        ep.sound("drip", 0.6 - 0.2 * i, -0.4)
        yield 0.8
    ep.hidden = False
    p.place(x + ln / 2 + 1.2, z)
    p.frozen = False
    ep.control, ep.light = "walk", "flash"
    if not ok:                                                # it heard you breathing
        gs.start(0.1)
        gs.x, gs.z = x - ln / 2 - 11.0, z + 4.0
        gs.y = ep.world.ground_y(gs.x, gs.z)
        gs.set("chase", "heard you breathe")
        gs.target = (p.x, p.z)
        ep.sound("stinger_low", 0.7)
        yield 8.0


def late_register(ep):
    ep.show_page("page_tessa")
    ep.wrong(10)
    ep.bark_lines(S.SCENES["5.register"])


def seg_5b(ep):
    """Night 3: getting Omar home."""
    p = ep.player
    ep.set_sky("night")
    ep.clock = "01:20"
    ep.flags.add("CULVERT_DONE")
    sx, sz = L.SNARE
    p.place(sx + 1.5, sz + 2.5)
    p.face(sx + 10, sz + 40)
    ep.omar.place(sx + 2.6, sz + 1.6)
    ep.omar.follow_player(p, 2.0, 1.9)
    ep.light = "flash"
    ep.obj = "escort"
    ep.guest.start(16.0, 0.7)
    yield from fade_in(ep)
    ep.tip("noise")
    ep.goal = (*L.CAMP, 9.0)
    yield lambda: p.distance(*L.CAMP) < 40.0
    ep.guest.stop()                                           # it has gone ahead of you
    yield from reach(ep, *L.CAMP, 8.0)
    ep.stand_by_fire(ep.tessa, L.SEAT_E)
    ep.tessa.fx = (1.0, 0.0, 0.2)
    ep.props["wet"] = ("kit:wet_patch", L.SEAT_E[0], ep.world.level.camp_y + 0.02, L.SEAT_E[1], 0.3, 1.3)
    ep.omar.follow = None
    ep.omar.walk([(L.SEAT_E[0] - 1.0, L.SEAT_E[1] - 0.8)])
    yield from say(ep, "5.back")
    ep.wrong(9)
    yield from gather(ep, 4)
    ep.obj = "relight"
    yield from use(ep, "fire", ep.world.fire, reach=3.0)
    ep.sound("match_strike", 0.8)
    ep.light_fire(1.0, 0.1)
    ep.sound("fire_ignite", 0.8)
    yield from say(ep, "5.relit")
    # ---- sleep, or walk up to the cabin alone
    ep.obj = "bed"                                            # this is what ends the night
    ep.door_open = ep.door_target = 1.0
    ep.guest.start(25.0, 0.8)
    if 10 not in ep.wd:
        ep.todo = [(S.LATE_REGISTER, False)]

        def signed():
            late_register(ep)
            ep.todo = [(S.LATE_REGISTER, True)]
            ep.obj = "bed_back"
        ep.add("register", spot(ep, "register"), signed, prompt="Sign the register", reach=2.4, cone=34)
    x, z, yaw = L.TENT_LEAH
    yield from use(ep, "tent", (x, ep.world.level.camp_y + 0.5, z), prompt="Go to bed", reach=3.0, cone=38)
    ep.guest.stop()
    ep.todo = []
    ep.remove("register")
    yield from fade_out(ep, 1.0)
    return "6"


# ================================================================== SEGMENT 6
def seg_6(ep):
    """Day 3: Pryce's cabin."""
    p = ep.player
    ep.set_sky("morning")
    out_of_bed(ep)
    ep.truck = False
    ep.omar.place(L.CAMP[0] - 2.0, L.CAMP[1] - 1.4)
    ep.omar.face = (p.x, p.z)
    ep.stand_by_fire(ep.tessa, L.SEAT_E)
    yield from fade_in(ep)
    ep.obj = "omar"
    yield from use(ep, "omar", person(ep.omar), reach=3.2)
    yield from say(ep, "6.plan")
    yield from fade_out(ep)
    ep.tessa.visible = False
    cx, cy, cz = spot(ep, "crate")
    wx, wy, wz = spot(ep, "back_window")
    p.place(cx - 3.0, cz - 3.5)
    p.face(wx, wz)
    ep.omar.place(cx - 1.0, cz - 3.0)
    ep.omar.face = (wx, wz)
    ep.obj = "breakin"
    yield from fade_in(ep)
    ep.add("front", spot(ep, "cabin_door"), lambda: (ep.sound("door_locked", 0.8), ep.say("Locked. There's a window round the back.", 3.0)),
           prompt="Open the door", reach=2.6, keep=True)
    yield from use(ep, "crate", (cx, cy, cz), prompt="Push the crate under the window", reach=3.0, hold=1.5, cone=40)
    ep.sound("wood_drop", 0.7)
    ep.props["crate2"] = ("wooden_crate_01", wx, ep.world.ground_y(wx, wz - 0.7), wz - 0.6, 0.1, 1.0)
    yield from use(ep, "window", (wx, wy, wz), prompt="Climb in", reach=3.0, cone=45)
    ep.remove("front")
    yield from fade_out(ep, 0.2)
    p.place(wx + 0.2, L.CABIN[1] - 1.2)
    p.face(L.CABIN[0] + 1.5, L.CABIN[1])
    ep.omar.place(L.CABIN[0] - 0.4, L.CABIN[1] + 0.6)
    ep.omar.face = (p.x, p.z)
    yield from fade_in(ep)
    yield from say(ep, "6.inside")
    ep.obj = "search"
    ep.add("wedding", spot(ep, "wedding"), lambda: (ep.show_page("photo_wedding"), ep.bark_lines(S.SCENES["6.wedding"])),
           prompt="The photograph", reach=2.4)
    ep.add("drawer", spot(ep, "drawer"), lambda: (ep.show_page("note_diary"), ep.bark_lines(S.SCENES["6.diary"])),
           prompt="Open the drawer", reach=2.2, cone=26)
    yield from use(ep, "wall", spot(ep, "photo_wall"), prompt="Look at the wall", reach=2.8, cone=32)
    yield from page(ep, "photo_2012")
    yield from say(ep, "6.wall")
    yield from page(ep, "note_got_out")
    for k in ("note_rules", "note_gather", "page_1923", "page_1958"):
        ep.keep_page(k)
    # ---- the tapes, any order
    ep.obj = "tapes"
    ep.counters = [("Tapes", 0, 3)]
    tx, ty, tz = spot(ep, "tapes")
    heard = set()
    for i in (1, 2, 3):
        ep.add(f"tape{i}", (tx - 0.22 + 0.22 * (i - 1), ty, tz), prompt=("Tape: Aug 15", "Tape: Aug 18", "Tape: Aug 20")[i - 1], reach=2.4, cone=24)
    while len(heard) < 3:
        yield lambda: any(f"tape{i}" in ep.used and i not in heard for i in (1, 2, 3))
        for i in (1, 2, 3):
            if f"tape{i}" in ep.used and i not in heard:
                heard.add(i)
                ep.sound("tape_click", 0.9)
                yield from say(ep, f"6.tape{i}")
                ep.sound("tape_click", 0.9)
                ep.counters = [("Tapes", len(heard), 3)]
    ep.counters = []
    ep.omar.clip = "sit"
    yield from say(ep, "6.confess")
    ep.remove("wedding", "drawer")
    # ---- SCARE 5: the hand on the shoulder
    ep.obj = "key"
    ep.omar.clip = "idle"
    yield from use(ep, "keys", spot(ep, "keys"), prompt="Take the shed key", reach=2.4, cone=32)
    yield 0.4
    kx, _, kz = spot(ep, "keys")
    if abs(p.x - L.CABIN[0]) > 3.2 or abs(p.z - L.CABIN[1]) > 2.5:
        p.place(L.CABIN[0], L.CABIN[1])
    p.face(kx, kz)
    b = p.flat_front
    hx, hz = p.x - b[0] * 1.0, p.z - b[2] * 1.0
    ep.pryce.place(hx, hz)
    ep.rifle = True
    ep.pryce.face_target = (p.x, p.z)
    ep.pryce.yaw = math.atan2(p.x - hx, p.z - hz)
    ep.sound("hand_slap", 0.5)
    ep.sound("creak", 0.8)
    p.face(hx, hz)
    p.pitch = 4.0
    ep.scare()
    yield ep.scare_hold
    ep.omar.place(L.CABIN[0] - 1.2, L.CABIN[1] + 0.8)
    ep.omar.clip = "terrified"
    ep.omar.face = (hx, hz)
    yield from say(ep, "6.pryce")
    ep.door_target = 1.0
    dx, _, dz = spot(ep, "cabin_door")
    ep.omar.walk([(dx, L.CABIN[1] + 2.0), (dx, dz + 2.0), (dx + 8.0, dz + 12.0)], 4.0)
    ep.sound("door_slam", 0.6)
    yield 3.0
    ep.omar.visible = False
    ep.flags.add("LANTERN")
    ep.held = ("Lantern_01", 0.3, 0.62, 0.6, 1.1, (1.0, 0.6, 0.25))
    yield from say(ep, "6.ran")
    ep.held = None
    # ---- the hum
    yield from fade_out(ep)
    ep.pryce.hide()
    ep.rifle = False
    ep.set_sky("evening")
    ep.light_fire(0.8)
    at_camp(ep, 1.0, -5.5)
    ep.omar.place(L.CAMP[0] - 6.5, L.CAMP[1] + 4.0, 1.2, clip="sit")
    x, z = L.CAMP[0] + 4.6, L.CAMP[1] + 1.4
    ep.tessa.place(x, z, 1.4, clip="sit")
    p.face(x, z)
    ep.tip("lantern")
    yield from fade_in(ep)
    ep.sound("whistle_two", 0.5, 0.2)
    ep.cap("whistle")
    yield 2.0
    yield from say(ep, "6.hum")
    ep.wrong(11)
    yield 2.0
    yield from evening_register(ep, "page_night4", "6.register")
    return "7"


# ================================================================== SEGMENT 7
def seg_7(ep):
    """Night 4: the hunt."""
    p = ep.player
    camp_night(ep, 1.0)
    ep.flags.add("LANTERN")
    ep.flags -= {"PRYCE_ALIVE", "PRYCE_DEAD"}
    ep.clock = "22:00"
    ep.music = "mus_unease"
    fx, fz = L.FIRE
    at_camp(ep, 0.5, 3.6)
    ep.omar.place(fx - 1.9, fz - 0.2)
    ep.tessa.place(fx + 8.0, fz + 1.0, -1.5)
    pr = ep.pryce
    pr.stand(fx - 2.0, fz - 16.0)
    ep.rifle = True
    pr.lantern = True
    pr.walk_to([(fx - 0.5, fz - 4.6)])
    yield from fade_in(ep)
    t0 = ep.t
    yield lambda: pr.state == "stand" or ep.t - t0 > 18.0
    ep.omar.face = (pr.x, pr.z)
    yield from say(ep, "7.hand")
    ep.omar.walk([(fx - 8.0, fz - 2.0), (fx - 18.0, fz - 14.0), (fx - 30.0, fz - 30.0)], 4.6)
    pr.walk_to([(fx - 8.0, fz - 4.0), (fx - 20.0, fz - 18.0), (fx - 34.0, fz - 36.0)], 2.8)
    yield 1.5
    yield from say(ep, "7.split")
    ep.tessa.walk([(L.DOCK[0] + 1.0, L.DOCK_Z), (L.DOCK[1] - 2.0, L.DOCK_Z)], 3.6)
    ep.obj = "hunt"
    ep.light = "lantern"
    ep.tip("lantern")
    yield 3.0
    start = ep.t
    ep.guest.start(30.0, 1.0)
    lx, lz = L.HOLLOW_LOG
    loop = [(-112.0, 30.0), (-138.0, 22.0), (-140.0, -6.0), (-108.0, -8.0)]
    state = {"i": 0, "bark": 14.0, "seen": False, "k": 0}

    def hunters(dt):
        if p.distance(ep.omar.x, ep.omar.z) > 30.0 or not ep.omar.path:
            ep.omar.visible = False
        if not ep.tessa.path:
            ep.tessa.visible = False
        if pr.state == "stand":                               # Pryce quarters the woods round the log
            pr.walk_to([loop[state["i"] % 4]], 1.8)
            state["i"] += 1
        state["bark"] -= dt
        if state["bark"] <= 0.0 and state["k"] < 2:
            ep.bark_lines([S.BARKS["7.pryce"][state["k"]]])
            state["k"] += 1
            state["bark"] = 25.0
        if not state["seen"] and p.distance(pr.x, pr.z) < 9.0 and not ep.world.sight_blocked(pr.x, pr.z, p.x, p.z):
            state["seen"] = True
            ep.barks("7.seen")
        if p.distance(lx, lz) < 26.0 and "omar_voice" not in ep.used:
            ep.used.add("omar_voice")
            ep.barks("7.omar")
    ep.tick = hunters
    ep.goal = (lx + 4.0, lz, 5.0)
    gx, gy, gz = spot(ep, "hollow_log")
    ep.props["phonelight"] = ("kit:flare", lx + 1.2, gy - 0.1, lz, 0.0, 0.12, (3.0, 3.2, 3.6))
    yield from use(ep, "log_omar", (gx, gy, gz), prompt="Look in the log", reach=3.4, cone=45)
    ep.goal = None
    ep.props.pop("phonelight", None)
    ep.tick = None
    ep.omar.place(gx + 1.2, gz + 0.3)
    ep.omar.clip = "crouch_idle"
    ep.omar.face = (p.x, p.z)
    yield from say(ep, "7.log")
    pr.hide()
    ep.obj = "boathouse"
    follow(ep, ep.omar)
    ep.guest.start(10.0, 1.0)

    def clock(dt):
        left = HUNT_TIME - (ep.t - start)
        ep.todo = [("Hurry", False)] if left > 0.0 else []
    ep.tick = clock
    ds = (L.DOCK[0], L.DOCK_Z)
    yield from reach(ep, *ds, 10.0)
    ep.tick, ep.todo = None, []
    ep.guest.stop()
    # ---- the dock
    ex, ez = L.DOCK_END
    pr.stand(ex - 5.4, ez + 0.75, face=(ex, ez), clip="aim")
    pr.lantern = False
    ep.props["lantern"] = ("Lantern_01", ex - 3.4, L.DOCK_Y, ez - 0.7, 0.3, 1.2, (1.0, 0.6, 0.25))
    ep.tessa.place(ex - 1.2, ez, math.pi / 2, clip="sit")
    ep.tessa.fx = (1.0, 0.0, 0.3)
    ep.props["hood"] = ("kit:hoodie", ex - 1.25, L.DOCK_Y + 0.75, ez, 0.0, 1.0)
    p.face(ex, ez)
    yield from say(ep, "7.dock")
    in_time = ep.t - start < HUNT_TIME
    p.place(ex - 8.0, ez - 0.45)
    ep.light = "flash"
    p.face(ex, ez)
    p.pitch = -4.0
    if in_time:
        yield from say(ep, "7.shout")
    else:
        yield 1.2
    # ---- SCARE 6: it turns
    ep.props.pop("hood", None)
    ep.tessa.place(ex - 1.2, ez, -math.pi / 2, clip="idle")
    ep.tessa.fx = (1.0, 0.0, 0.8)
    ep.eyes = True
    ep.sound("gunshot", 1.0)
    ep.flash_white = 0.5 if ep.g.settings.get("scare", "full") == "full" else 0.0
    ep.scare()
    yield ep.scare_hold
    if in_time:
        ep.sound("splash", 0.9)
        ep.say("\"WALT!\"", 2.0)
        ep.tessa.visible, ep.eyes = False, False
        yield 1.5
        pr.stand(clip="sit", face=(p.x, p.z))
        yield from say(ep, "7.alive")
        ep.flags.add("PRYCE_ALIVE")
    else:
        ep.tessa.place(ex - 4.6, ez + 0.6, -math.pi / 2, clip="idle")
        yield 0.35
        ep.sound("splash", 1.0)
        ep.tessa.visible, ep.eyes = False, False
        pr.hide()
        ep.rifle = False
        yield 1.6
        yield from say(ep, "7.dead")
        ep.flags.add("PRYCE_DEAD")
        ep.sound("item_pickup", 0.7)
    yield from fade_out(ep)
    ep.props.pop("lantern", None)
    pr.hide()
    ep.rifle = False
    ep.light_fire(1.2)
    ep.sit()
    ep.stand_by_fire(ep.omar, L.SEAT_W)
    ep.light = "off"
    yield from fade_in(ep)
    yield from say(ep, "7.vigil")
    yield from fade_out(ep, 1.0)
    return "8"


# ================================================================== SEGMENT 8
DAY_TASKS = (("wood", "Firewood"), ("CABLE_FOUND", "Find the battery cable"), ("CABLE_IN", "Fit the cable to the car"),
             ("KEROSENE", "Kerosene from the boathouse"), ("FLARE", "A flare gun"), ("OMAR_TALK", "Talk to Omar"))


def seg_8(ep):
    """Day 4: getting ready, with her beside you."""
    p = ep.player
    ep.flags |= {"LANTERN"}
    if not ep.flags & {"PRYCE_ALIVE", "PRYCE_DEAD"}:
        ep.flags.add("PRYCE_ALIVE")
    ep.flags -= {"CABLE_FOUND", "CABLE_IN", "KEROSENE", "FLARE", "OMAR_TALK", "FIRE_TEST_DONE"}
    ep.set_sky("morning")
    fx, fz = L.FIRE
    at_camp(ep, 1.0, 3.2)
    ep.omar.place(fx - 0.4, fz - 2.2)
    ep.tessa.place(fx - 4.0, fz - 9.5)
    ep.omar.face = p_xy = (fx - 4.0, fz - 9.5)
    p.face(*p_xy)
    ep.tessa.walk([(fx - 0.6, fz - 4.4)], 1.3)
    ep.held = None
    yield from fade_in(ep)
    yield 4.0
    yield from say(ep, "8.tessa")
    ep.set_sky("day", 60.0)
    ep.obj = "day4"
    ep.tip("tab")
    wood = [0]
    lv = ep.world.level

    def status():
        ep.counters = [("Firewood", wood[0], 10)]
        done = {"wood": wood[0] >= 10}
        ep.todo = [(label, done.get(k, k in ep.flags)) for k, label in DAY_TASKS]

    # ---- the bandage: only if you look closely
    def bandage():
        ep.dialog(S.SCENES["8.bandage"])
        ep.wrong(12)
    ep.add("bandage", lambda: (ep.tessa.x, ep.tessa.y + 1.32, ep.tessa.z), bandage, prompt="Look at the bandage", reach=2.6, cone=9)

    # ---- firewood: the block at camp and three dead trees
    blocks = {"log0": [spot(ep, "camp_wood"), 4]}
    for i, (x, z) in enumerate(L.DEAD_TREES):
        blocks[f"log{i + 1}"] = [(x, ep.world.ground_y(x, z) + 0.5, z), 2]
        ep.props[f"dead{i}"] = ("dead_tree_trunk", x, ep.world.ground_y(x, z), z, i * 1.9, 1.0)

    def chop(iid):
        def fn():
            blocks[iid][1] -= 1
            wood[0] += 1
            ep.sound("wood_chop", 0.9)
            ep.sound_from("wood_drop", p.x, p.z, 0.5)
            n = wood[0]
            ep.props[f"wood{n}"] = ("kit:log_chunk", L.CAMP_WOOD[0] - 1.2 + 0.24 * (n % 5), lv.camp_y + 0.1 + 0.2 * (n // 5),
                                    L.CAMP_WOOD[1] - 1.1, 0.1 * n, 1.0)
            if blocks[iid][1] > 0 and wood[0] < 10:
                post(iid)
            if wood[0] >= 10:
                ep.remove(*blocks)
            status()
        return fn

    def post(iid):
        ep.add(iid, blocks[iid][0], chop(iid), prompt="Chop a log", reach=3.0, hold=0.9, cone=36)
    for k in blocks:
        post(k)

    # ---- the cable: her footprints, from the car to the dock
    path = [(L.CAR[0] + 2.0, L.CAR[1] - 2.0), (-140.0, L.road_z(-140.0)), (-110.0, L.road_z(-110.0))] + L.TRAIL[1:] + \
           [(L.CAMP[0] + 4.0, L.CAMP[1] + 6.0), (L.DOCK[0], L.DOCK_Z), (L.CABLE[0], L.DOCK_Z - 0.6)]
    ep.trail("cable", path, "shoe", 1.6, old=True)
    cx, _, cz = spot(ep, "cable")
    ep.props["cable"] = ("kit:cable", L.CABLE[0], 0.02, L.CABLE[1], 0.5, 1.0)

    def cable():
        ep.props.pop("cable", None)
        ep.flags.add("CABLE_FOUND")
        ep.sound("splash_small", 0.6)
        ep.dialog(S.SCENES["8.cable"] + S.SCENES["8.cable2"])
        ep.add("car", (L.CAR[0], lv.gy(L.CAR[0], L.CAR[1]) + 0.9, L.CAR[1]), install, prompt="Fit the cable", reach=4.0, hold=2.0, cone=45)
        status()

    def install():
        ep.flags.add("CABLE_IN")
        ep.sound("car_part", 0.8)
        ep.dialog(S.SCENES["8.installed"])
        status()
    ep.add("cable", (cx, 0.25, cz), cable, prompt="Reach into the water", reach=2.8, hold=2.2, cone=40,
           glow=("model", "kit:cable", L.CABLE[0], 0.02, L.CABLE[1], 0.5, 1.0))

    # ---- kerosene
    kx, ky, kz = spot(ep, "fuel")
    ep.props["fuel"] = ("metal_jerrycan", kx, ky - 0.3, kz, 0.4, 1.0)

    def fuel():
        ep.props.pop("fuel", None)
        ep.flags.add("KEROSENE")
        ep.sound("pour", 0.7)
        ep.dialog(S.SCENES["8.kerosene"])
        status()
    ep.add("fuel", (kx, ky, kz), fuel, prompt="Take the kerosene", reach=2.8, cone=36)

    # ---- the flare gun
    ep.door_target = ep.door_open = 1.0
    if "PRYCE_ALIVE" in ep.flags:
        ep.pryce.place(L.CABIN[0] + 0.5, L.CABIN[1] + 0.9, 0.0)

        def talk():
            ep.flags.add("FLARE")
            ep.dialog(S.SCENES["8.pryce"])
            status()
        ep.add("pryce", person(ep.pryce), talk, reach=3.2)
    else:
        ep.truck = True

        def drawer():
            ep.flags.add("FLARE")
            ep.sound("door_unlock", 0.7)
            ep.dialog(S.SCENES["8.flare_dead"])
            status()
        ep.add("drawer", spot(ep, "drawer"), drawer, prompt="Unlock the drawer", reach=2.4, cone=30)

    # ---- Omar, by the woodpile, when she is out of earshot
    def omar_talk():
        ep.flags.add("OMAR_TALK")
        ep.tessa.walk([(L.CAMP[0] + 5.0, L.CAMP[1] + 6.0), (L.DOCK[0] + 4.0, L.DOCK_Z)], 2.0)
        ep.dialog(S.SCENES["8.omar"])
        status()
    ep.omar.place(L.CAMP_WOOD[0] + 1.7, L.CAMP_WOOD[1] - 0.9)
    ep.omar.face = L.CAMP_WOOD
    ep.add("omar", person(ep.omar), omar_talk, prompt="Talk to Omar, quietly", reach=3.0)
    ep.tessa.follow_player(p, 3.4, 2.3)
    lines = list(S.BARKS["8.day"])
    st = {"t": 25.0, "ready": False, "all": False, "dusk": False}

    def day(dt):
        st["t"] -= dt
        if st["t"] <= 0.0 and lines and ep.bark is None:
            ep.bark_lines([lines.pop(0)])
            st["t"] = 26.0
        if wood[0] >= 10 and "OMAR_TALK" in ep.flags and not st["ready"] and ep.quiet:
            st["ready"] = True
            x, z, _ = L.SEAT_N
            ep.add("seat", (x, lv.camp_y + 0.35, z), prompt="Wait for dusk", reach=2.8, hold=0.8, cone=34)
        # everything on the list: back to the fire, and the day ends by itself
        if not st["all"] and wood[0] >= 10 and all(k == "wood" or k in ep.flags for k, _ in DAY_TASKS) and ep.quiet:
            st["all"] = True
            ep.obj = "wait_dusk"
            ep.todo, ep.counters = [], []
            ep.say("That's everything. Back to the fire, to wait for dark.", 6.0)
        if st["all"] and p.distance(*L.FIRE) < 9.0 and ep.quiet:
            st["dusk"] = True
    ep.tick = day
    status()
    yield lambda: "seat" in ep.used or st["dusk"]
    yield from fade_out(ep)
    return "8b"


def seg_8b(ep):
    """Dusk: the fire test."""
    p = ep.player
    ep.set_sky("sunset")
    ep.set_sky("dusk", 60.0)
    ep.light_fire(1.6)
    ep.fire_logs = 5
    fx, fz = L.FIRE
    p.place(fx + 0.6, fz - 2.9)
    ep.omar.place(fx - 0.8, fz - 2.7)
    tx, tz = fx + 9.5, fz + 1.0
    ep.tessa.place(tx, tz, -1.6)
    p.face(tx, tz)
    ep.omar.face = (tx, tz)
    ep.held = ("kit:torchstick", 0.2, 0.24, 0.5, 1.0, None, 0.2, 0.5)
    ep.obj = "firetest"
    yield from fade_in(ep)
    yield 1.5
    i = yield from ask(ep, "8.test")
    if i == 1:
        ep.flags.add("TEST_SKIPPED")
        ep.flags.discard("FIRE_TEST_DONE")
        yield from say(ep, "8.skip")
        yield from fade_out(ep, 1.0)
        return "9"
    ep.flags.discard("TEST_SKIPPED")
    yield from say(ep, "8.call")
    ep.tessa.walk([(fx + 6.6, fz + 0.8)], 0.8)
    for k in range(20):
        ep.tessa.fx = (0.3, 0.015 * k, 0.0)
        yield 0.12
    ep.sound("hiss", 0.5)
    if len(ep.wd) >= 8:
        yield from say(ep, "8.list")
    ep.tessa.walk([(fx + 4.4, fz + 0.6)], 0.8)
    for k in range(20):
        ep.tessa.fx = (0.6, 0.3 + 0.045 * k, 0.1)
        yield 0.12
    yield from say(ep, "8.warm")
    ep.omar.clip = "cry"
    ep.tessa.place(tx, tz, -1.6)
    ep.tessa.fx = (0.0, 0.0, 0.0)
    ep.music = "mus_unease"
    yield from say(ep, "8.truth")
    ep.tessa.walk([(tx + 14.0, tz - 4.0)], 1.2)
    ep.flags.add("FIRE_TEST_DONE")
    yield 4.0
    yield from fade_out(ep, 1.0)
    return "9"


# ================================================================== SEGMENT 9
def seg_9(ep):
    return (yield from last_night(ep, 0.0))


def seg_9b(ep):
    return (yield from last_night(ep, LOW_AT - 12.0))


def last_night(ep, start):
    """Night 5: the fire, the voices, the ways out. Returns the ending's segment id."""
    p = ep.player
    ep.flags |= {"LANTERN"}
    if start < 60:
        ep.flags.discard("HEARD_DAD")
    if not ep.flags & {"FIRE_TEST_DONE", "TEST_SKIPPED"}:
        ep.flags |= {"FIRE_TEST_DONE", "CABLE_IN", "KEROSENE", "FLARE"}             # (started cold with F6)
    ep.flags.add("OMAR_ALIVE")
    ep.set_sky("fog")
    fx, fz = L.FIRE
    at_camp(ep, -1.2, 2.6)
    ep.omar.place(fx - 2.0, fz - 0.6, 1.5)
    lv = ep.world.level
    N = ep.night = {"min": start, "fuel": 1.0, "logs": 10 if start < 60 else 2, "alone": 0.0, "out": 0.0,
                    "carry": 0, "end": None, "under": 0, "fetched": False, "grabbed": False, "tb": 12.0, "ob": 30.0}
    ep.light_fire(1.0)
    ep.fire_logs = 4
    ep.props["pile"] = ("kit:log_chunk", L.CAMP_WOOD[0] - 1.0, lv.camp_y + 0.1, L.CAMP_WOOD[1] - 1.1, 0.0, 1.0)
    ep.obj = "night5"
    taunts, omars = list(S.BARKS["9.tessa"]), list(S.BARKS["9.omar"])
    if "TEST_SKIPPED" in ep.flags:
        ep.tessa.place(fx + 8.5, fz + 2.0, -1.6, clip="crouch_idle")
    yield from fade_in(ep)
    if start < 60:
        yield from say(ep, "9.start")
    ep.tip("fire", 10.0)

    def feed():
        if N["carry"]:
            N["logs"] += N["carry"]
            N["carry"] = ep.carrying = 0
        if N["logs"] > 0:
            N["logs"] -= 1
            N["fuel"] = min(1.35, N["fuel"] + 0.85)
            ep.sound("wood_drop", 0.8)
            ep.sound("fire_ignite", 0.4)
        else:
            ep.say("No logs left.", 2.0)

    def go(which):
        def fn():
            N["end"] = which
        return fn

    def water():
        N["under"] += 1
        if N["under"] == 1:
            if "OMAR_ALIVE" in ep.flags:
                ep.dialog(S.SCENES["9.under_warn"])
        elif N["under"] == 2:
            ep.light_dead = 1.5
            ep.dialog(S.SCENES["9.under_warn2"])
        else:
            N["end"] = "E"
            return
        into_water()

    def into_water():
        ex, ez = L.DOCK_END
        ep.add("water", (ex + 0.9, 0.3, ez), water, hold=0.8, reach=3.4, cone=40,
               prompt=("Go down the ladder", "Go down to him", "Let go")[min(2, N["under"])])
    ep.add("feed", (fx, ep.world.fire[1], fz), feed, reach=3.2, cone=34, keep=True, glow=("kit", "fire"))
    into_water()
    cx, cz = L.CANOE_SPOT
    if "KEROSENE" in ep.flags:
        ep.add("canoe", (cx, 0.4, cz), go("D"), prompt="Take the canoe (leave now)", reach=3.4, hold=1.2, cone=34,
               glow=("model", "kit:canoe", cx, 0.03, cz, math.pi / 2, 1.0))
    if "FLARE" in ep.flags:
        ep.add("climb", spot(ep, "tower_base"), go("C"), prompt="Climb, with the flare gun", reach=3.8, hold=0.8, cone=45)

    def tick(dt):
        m0 = N["min"]
        N["min"] += dt * CLOCK_RATE
        m = N["min"]
        ep.clock = "%02d:%02d" % (((NIGHT_START + int(m)) // 60) % 24, (NIGHT_START + int(m)) % 60)
        N["fuel"] = max(0.0, N["fuel"] - dt * CLOCK_RATE / LOG_MINUTES)
        ep.fire_target = 0.12 + 0.95 * min(1.3, N["fuel"]) if N["fuel"] > 0.0 else 0.0
        ep.counters = [("Logs", N["logs"], 10)] + ([("Carrying", N["carry"], 3)] if N["carry"] else [])
        ep.fire_logs = 1 + int(3 * min(1.0, N["fuel"]))
        home = p.distance(fx, fz) < 11.5
        # ---- the figures in the trees: more, and nearer, as the night goes on
        dark = max(0.0, min(1.0, (m - 100.0) / 320.0)) if m < FIRST_LIGHT else 0.0
        n = int(14 * dark)
        r0 = 30.0 - 12.0 * dark
        ep.figures = []
        for i in range(n):
            a = i * 2.399 + 0.3
            r = r0 + 5.0 * ((i * 37) % 10) / 10.0
            x, z = fx + math.sin(a) * r, fz + math.cos(a) * r
            if p.distance(x, z) > 9.0:                        # walk at one and it is not there
                ep.figures.append((x, z, 0.8))
        # ---- it walks the edge of the light, and hunts you outside it
        if m < FIRST_LIGHT and not ep.guest.active:
            ep.guest.start(8.0, 1.0)
        if m >= FIRST_LIGHT and ep.guest.active:
            ep.guest.stop()
        # ---- voices
        N["tb"] -= dt
        if N["tb"] <= 0.0 and ep.bark is None and m < FIRST_LIGHT and "TEST_SKIPPED" not in ep.flags and taunts:
            ep.bark_lines([taunts.pop(0)])
            N["tb"] = 42.0
        if "OMAR_ALIVE" in ep.flags:
            N["ob"] -= dt
            if N["ob"] <= 0.0 and ep.bark is None and omars:
                ep.bark_lines([omars.pop(0)])
                N["ob"] = 55.0
            if m0 < 360 <= m:
                ep.barks("9.three")
            if home:
                N["alone"] = max(0.0, N["alone"] - dt * 0.5)
            else:
                if N["alone"] < 0.5 <= N["alone"] + dt:
                    ep.barks("9.dark")
                N["alone"] += dt
            if N["alone"] > 180.0 or (N["fuel"] <= 0.0 and not home and N["out"] > 12.0):
                ep.flags.discard("OMAR_ALIVE")
                ep.omar.visible = False
                ep.say("Somewhere behind you, Omar stops shouting.", 5.0)
        # ---- no fire
        if N["fuel"] <= 0.0 and m < FIRST_LIGHT:
            if home and not N.get("out_said"):
                N["out_said"] = True
                ep.bark_lines(S.SCENES["9.out"][:1])      # Tessa's line is on the restart card
            N["out"] += dt
            if home and N["out"] > 7.0 and ep.quiet:
                ep.restart("There. That's better.")
        else:
            N["out"], N["out_said"] = 0.0, False
    ep.tick = tick
    # ---- 01:00, Dad
    if start < DAD_AT:
        yield lambda: N["min"] >= DAD_AT or N["end"]
        if N["end"]:
            return N["end"]
        ep.sound("whistle_two", 0.3, p.side_of(*L.LAKE_C))
        yield from say(ep, "9.dad")
        ep.sound("whistle_two", 0.5, p.side_of(*L.LAKE_C))
        ep.cap("whistle")
        yield 2.0
        i = yield from ask(ep, "9.whistle")
        if i == 0:
            ep.flags.add("HEARD_DAD")
            ep.sound("whistle_two", 1.0)
            yield 3.0
            ep.sound("whistle_two", 0.25, p.side_of(*L.ISLAND))
            yield from say(ep, "9.whistle")
        else:
            yield from say(ep, "9.nowhistle")
    # ---- 04:00, the last logs
    yield lambda: N["min"] >= LOW_AT or N["end"] or near_dock(ep)
    if N["end"]:
        return N["end"]
    if N["min"] >= LOW_AT:
        ep.checkpoint("9b")
        N["logs"], N["fuel"] = 0, 0.9
        if "OMAR_ALIVE" in ep.flags:
            yield from say(ep, "9.low")
        ep.obj = "logs"
        wx, wy, wz = spot(ep, "boathouse_wood")

        def take():
            N["carry"] = ep.carrying = 3
            N["fetched"] = True
            ep.sound("wood_drop", 0.7)
        ep.add("woodpile", (wx, wy, wz), take, prompt="Take the last logs", reach=3.0, hold=1.0, cone=38, glow=("model", "kit:log_chunk", wx, wy, wz, 0.0, 1.0))
    yield lambda: near_dock(ep) or N["fetched"] or N["end"] or N["min"] >= FIRST_LIGHT
    if N["end"]:
        return N["end"]
    if N["min"] < FIRST_LIGHT:
        yield from dock_hand(ep)
    ep.obj = "night5"
    # ---- first light
    yield lambda: N["min"] >= FIRST_LIGHT or N["end"]
    if N["end"]:
        return N["end"]
    ep.set_sky("dawn", 20.0)
    ep.guest.stop()
    yield lambda: N["min"] >= DAWN_AT or N["end"]
    if N["end"]:
        return N["end"]
    ep.tick = None
    ep.clock, ep.counters = "05:40", []
    ep.figures = []
    ep.remove("climb", "water", "feed", "woodpile")
    ep.carrying = 0
    ep.fire_target = 0.15
    ep.set_sky("dawn")
    ep.obj = "car"
    if "CABLE_IN" in ep.flags:
        ep.add("car", (L.CAR[0], lv.gy(L.CAR[0], L.CAR[1]) + 0.9, L.CAR[1]), go("A"), prompt="Get in. Drive", reach=4.2, cone=45)
    else:
        ep.obj = "cross"
        ep.say("The car has no battery cable. There is only the canoe.", 6.0)
        ep.add("canoe", (cx, 0.4, cz), go("D"), prompt="Take the canoe", reach=3.4, hold=0.8, cone=34)
    if "OMAR_ALIVE" in ep.flags and "TEST_SKIPPED" not in ep.flags:
        follow(ep, ep.omar)
    ep.goal = (L.CAR[0], L.CAR[1], 4.0) if "CABLE_IN" in ep.flags else None
    yield lambda: N["end"]
    if N["end"] == "A" and ("TEST_SKIPPED" in ep.flags or "OMAR_ALIVE" not in ep.flags):
        return "B"
    return N["end"]


def near_dock(ep):
    """On the boards over the water (the dock or the boathouse), late enough, and not grabbed yet."""
    p = ep.player
    return ep.night["min"] > DAD_AT and not ep.night["grabbed"] and p.distance(L.DOCK[0], L.DOCK_Z) < 16.0 \
        and p.y > 0.4 and ep.world.surface(p.x, p.z, p.y) == "wood"


def dock_hand(ep):
    """SCARE 7: the hand through the boards."""
    p = ep.player
    ep.night["grabbed"] = True
    ep.guest.stop()
    ep.barks("9.boards")
    yield 1.3
    if ep.world.surface(p.x, p.z, p.y) != "wood":             # already off the boards: it missed you
        return
    f = p.flat_front
    x, z, floor = p.x + f[0] * 0.75, p.z + f[2] * 0.75, p.y
    ep.bark_q, ep.bark = [], None
    ep.carrying = 0
    ep.props["hand"] = ("kit:hand_wet", x, floor + 0.12, z, 0.4, 1.6, (0.03, 0.04, 0.04), -1.2)
    ep.grab = 0.0
    p.pitch = -58.0
    ep.scare()
    ep.tip("free", 6.0)
    ep.props["dad"] = ("kit:dadface", x, floor + 0.03, z - 0.35, 0.0, 1.0, (0.12, 0.14, 0.14))
    yield 0.1 if ep.g.settings.get("scare", "full") == "full" else 0.8       # one frame, more or less
    ep.props.pop("dad", None)
    yield lambda: ep.grab >= 1.0
    ep.grab = None
    ep.props.pop("hand", None)
    ep.carrying = ep.night["carry"]
    ep.sound("splash", 0.7)
    p.pitch = -10.0
    yield 0.5


# ================================================================== ENDINGS
def seg_A(ep):
    """DAWN."""
    p = ep.player
    ep.set_sky("dawn")
    ep.obj = "leave"
    ep.sound("engine_start", 0.9)
    if "PRYCE_ALIVE" in ep.flags:
        ep.pryce.stand(*L.PRYCE_PORCH, face=(L.LOT[0], L.road_z(L.LOT[0])))
    d = ep.activity = Drive(ep, L.LOT[0], L.CAR_ROAD_START - 8.0)
    d.v = 2.0
    ep.car_at = None
    yield from fade_in(ep)
    yield from say(ep, "A.start")
    if "PRYCE_ALIVE" in ep.flags:
        yield 1.0
        yield from page(ep, "page_last")
    ep.tip("drive")
    ex = -246.0
    ep.tessa.place(ex, L.road_z(ex), math.pi / 2)
    ep.tessa.fx = (0.8, 0.25, 0.0)
    yield lambda: d.x < ex + 48.0
    ep.barks("A.road")
    stopped = [0.0]
    while d.x > ex + 2.6:
        near = d.x - ex < 24.0
        if near:                                              # you cannot drive round her
            step = 3.0 * ep.g.dt
            ep.tessa.z += max(-step, min(step, d.z - ep.tessa.z))
        if near and d.v < 0.9:                                # you braked
            stopped[0] += ep.g.dt
            if stopped[0] > 0.6:
                yield from say(ep, "B.stop")
                yield from fade_out(ep)
                return "B"
        yield None
    ep.tessa.visible = False
    ep.sound("splash", 1.0)
    ep.flash_white = 0.35
    ep.shake = 0.8
    ep.say("She bursts. Water. Only water.", 3.0)
    yield lambda: d.x < -276.0 or d.done
    ep.music = "mus_dawn"
    yield from say(ep, "A.after")
    yield from fade_out(ep, 0.8)
    if "HEARD_DAD" in ep.flags:
        ep.activity = None
        ep.stand()
        ep.car_at = None
        ex, ez = L.DOCK_END                                   # the last lookout over the water
        p.place(-60.0, 70.0)
        p.face(*L.ISLAND)
        p.pitch = -2.0
        yield from fade_in(ep)
        ep.sound("whistle_two", 0.9)
        yield 3.0
        ep.sound("whistle_two", 0.25, 0.1)
        yield from say(ep, "A.lookout")
        yield from fade_out(ep, 0.8)
    ep.finish("dawn")
    yield None


def seg_B(ep):
    """PASSENGER."""
    ep.set_sky("morning")
    d = ep.activity = Drive(ep, L.LOT[0], L.CAR_ROAD_START, speed=5.0)
    ep.car_at = None
    ep.held = None
    yield from fade_in(ep)
    yield 4.0
    yield from say(ep, "B.drive")
    yield 1.5
    for i in range(3):
        ep.sound("drip", 0.9)
        yield 0.8
    yield from fade_out(ep, 0.4)
    ep.sound("drip", 1.0)
    yield 1.2
    ep.finish("passenger")
    yield None


def seg_C(ep):
    """SIGNAL."""
    p = ep.player
    ep.set_sky("night")
    ep.clock = "04:10"
    with_omar = "OMAR_ALIVE" in ep.flags
    ep.omar.visible = with_omar
    yield from climb(ep)
    ep.obj = "signal"
    ep.held = ("kit:flaregun", 0.16, 0.16, 0.36, 1.0, None, 0.0, 0.0)
    yield from use(ep, "flare", lambda: tuple(ep.eye() + p.front * 1.5), prompt="Fire the flare", reach=3.0, cone=60)
    ep.sound("flare", 1.0)
    ep.held = None
    p.face(*L.CAMP)
    p.pitch = -16.0
    lit = dict(ep.env)
    lit.update(moon_dir=(0.1, 0.9, 0.1), moon_col=(2.4, 0.30, 0.18), sky_up=(0.16, 0.03, 0.025), sky_down=(0.05, 0.01, 0.01),
               fog_col=(0.05, 0.010, 0.010))
    ep.env = ep.env_to = lit
    ep.figures = []
    for i in range(46):                                       # all the way round the lake, in the shallows
        a = 2.2 + i * 0.055
        for k in np.linspace(1.15, 0.8, 30):
            x, z = L.LAKE_C[0] + math.cos(a) * L.LAKE_R[0] * k, L.LAKE_C[1] + math.sin(a) * L.LAKE_R[1] * k
            if ep.world.ground_y(x, z) < -0.1:
                ep.figures.append((x, z, 3.0))
                break
    yield 2.0
    yield from say(ep, "C.flare")
    ep.set_sky("night", 2.0)
    ep.figures = []
    yield 2.5
    yield from fade_out(ep, 1.0)
    ep.set_sky("dawn")
    ep.clock = ""
    yield from fade_in(ep)
    ep.sound("horn", 0.5)
    yield from say(ep, "C.dawn")
    yield from say(ep, "C.omar" if with_omar else "C.alone")
    yield from say(ep, "C.register")
    yield from fade_out(ep)
    ep.finish("signal")
    yield None


def seg_D(ep):
    """CROSSING."""
    ep.set_sky("night")
    ep.light = "lantern"
    ep.flags.add("LANTERN")
    ep.obj = "cross"
    cx, cz = L.CANOE_SPOT
    a = ep.activity = Canoe(ep, cx, cz + 1.6, 1.40, (100.0, 130.0), 9.0)   # (past the island)
    yield from fade_in(ep)
    yield from say(ep, "D.start")
    ep.tip("canoe")
    yield lambda: a.left < a.far * 0.8
    for i in range(3):
        ep.sound("knock", 0.5, -0.3 + 0.3 * i)
        ep.cap("knock")
        yield 1.4
    ep.barks("D.knock")
    yield lambda: a.left < a.far * 0.5
    for i in range(14):                                       # faces, just under the surface
        ang = i * 2.399
        r = 1.8 + 3.4 * (i % 5) / 4.0
        ep.props[f"face{i}"] = ("kit:dadface", a.x + math.sin(ang) * r, 0.012, a.z + math.cos(ang) * r, ang, 0.8, (0.03, 0.04, 0.04))
    yield from say(ep, "D.faces")
    yield lambda: a.done or a.left < a.far * 0.12
    for i in range(14):
        ep.props.pop(f"face{i}", None)
    ep.player.face(*L.DOCK_END)
    yield from say(ep, "D.end")
    yield from fade_out(ep, 1.0)
    ep.finish("crossing")
    yield None


def seg_E(ep):
    """UNDER."""
    p = ep.player
    ep.set_sky("night")
    ex, ez = L.DOCK_END
    p.place(ex - 0.5, ez)
    p.face(*L.ISLAND)
    ep.fade = 0.0
    yield from say(ep, "E.under")
    ep.sound("splash_small", 0.5)
    yield from fade_out(ep, 5.0)                              # no sound at all
    ep.set_sky("dawn")
    ep.omar.place(L.CAMP[0] - 2.0, L.CAMP[1] + 0.5, 1.4, clip="sit")
    p.place(L.CAMP[0] + 12.0, L.CAMP[1] + 3.0)
    p.face(*L.CAMP)
    p.pitch = -4.0
    yield from fade_in(ep)
    yield from reach(ep, *L.CAMP, 5.5)
    yield from say(ep, "E.dawn")
    yield from fade_out(ep)
    in_cabin(ep)
    ep.omar.visible = False
    dead = "PRYCE_DEAD" in ep.flags
    if not dead:
        ep.pryce.stand(*L.PRYCE_PORCH, face=(p.x, p.z))
        ep.rifle = True
    yield from fade_in(ep)
    yield from sign(ep, "page_left")
    yield from say(ep, "E.register_dead" if dead else "E.register")
    yield from fade_out(ep, 1.0)
    ep.finish("under")
    yield None


SEGMENTS = {"1": seg_1, "1b": seg_1b, "2": seg_2, "2b": seg_2b, "3": seg_3, "4": seg_4, "4b": seg_4b, "5": seg_5, "5b": seg_5b,
            "6": seg_6, "7": seg_7, "8": seg_8, "8b": seg_8b, "9": seg_9, "9b": seg_9b,
            "A": seg_A, "B": seg_B, "C": seg_C, "D": seg_D, "E": seg_E}
ENDINGS = ("A", "B", "C", "D", "E")
