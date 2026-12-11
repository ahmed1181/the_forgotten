"""THE LAST CAMPFIRE - where everything is (data only, metres, y up).

Lake Wren campground. The access road runs east-west along z = road_z(x) through the forest. At its west
end: a low bridge, the gate, the parking lot and the host cabin (the trail register is inside). A trail
leads from the road past a culvert down to site 9 on the lake's west shore (tents, fire, dock, boathouse);
another climbs from there to the fire tower. Wren Island is out in the lake.

Change positions here: terrain pads, road gaps, tree clearings, colliders and the story all read
these values.
"""
import math

HALF = 300.0                          # playable square: [-HALF, HALF] on x and z
LAKE_C = (70.0, 90.0)                 # lake centre and radii (an ellipse with a wobbly shore)
LAKE_R = (150.0, 95.0)
CAMP = (-70.0, 84.0)                  # site 9: OUR campsite by the water (the fire ring centre)


def road_z(x):
    """The gravel access road's centre line (works on floats and NumPy arrays)."""
    try:
        return -20.0 + 25.0 * math.sin(x / 90.0)
    except TypeError:
        import numpy as np
        return -20.0 + 25.0 * np.sin(np.asarray(x) / 90.0)


ROAD_HALF = 3.2                       # half width of the gravel road
GATE_X = -163.0                       # the campground gate across the road
REGISTER = (-158.5, road_z(-158.5) + 4.6)      # the trail register stand (north verge, by the gate)
LOT = (-151.0, road_z(-151.0) + 7.5)            # gravel parking area where you leave the car
CAR = (LOT[0] + 1.5, LOT[1] + 0.5, 1.92)        # x, z, yaw (radians): the car, nose to the road
CABIN = (-146.0, -63.5)               # the host cabin (centre); its door faces north, to the road
CABIN_SIZE = (7.0, 5.6)               # outside walls, x by z
CABIN_YAW = 0.0
WOODPILE = (CABIN[0] + 5.2, CABIN[1] + 0.5)     # split firewood under a lean-to, east wall
SITE3 = (-121.0, -28.0)               # an empty campsite (fire ring + table, nobody there)
OUTHOUSE = (-80.0, road_z(-80.0) - 6.5)
SITE4 = (-95.0, -20.0)                # another empty site, where the trail passes
DOCK_Z = 98.0                         # the dock runs east from the shore along this line
DOCK = (-62.5, -37.0)                 # its x range
DOCK_HALF = 1.15                      # half width
DOCK_Y = 0.72                         # top of the planks above the water
DOCK_END = (-38.5, DOCK_Z)
BOATHOUSE = (-67.5, 110.5)            # centre; open front faces the dock (-z), a slip door the lake (+x)
BOATHOUSE_SIZE = (7.0, 6.0)
ISLAND = (18.0, 96.0)                 # Wren Island
ISLAND_R = 14.0
TOWER = (-128.0, 166.0)               # the fire tower
TOWER_H = 15.0                        # cab floor above the ground
TOWER_HALF = 2.3
CULVERT = (-95.0, 2.0)                # drainage pipe beside the trail (a hiding place)
HOLLOW_LOG = (-120.0, 10.0)
SNARE = (-112.0, -108.0)              # the clearing with the rope trap
SHED = (-156.5, -67.0)
TRUCK = (-136.6, -56.5, 2.7)          # the host's pickup (x, z, yaw)
POLE = (-153.2, -58.5)                # the telephone pole
BRIDGE_X = -215.0                     # the low bridge (it floods on day 2)
DADS_ROCK = (CAMP[0] + 11.5, CAMP[1] + 4.0)
CAMP_WOOD = (CAMP[0] - 7.5, CAMP[1] + 3.0)      # our woodpile and chopping block
CANOE_SPOT = (-47.0, DOCK_Z + 2.2)    # where the canoe is tied up
CANOE_LAND = (ISLAND[0] - ISLAND_R + 1.5, ISLAND[1] - 1.0)
CARVED_TREE = (ISLAND[0] + 3.0, ISLAND[1] + 2.5)
CABLE = (-52.0, DOCK_Z - 1.6)         # the battery cable in the shallows by the dock
DEAD_TREES = [(CAMP[0] - 13.0, CAMP[1] - 9.0), (CAMP[0] - 15.0, CAMP[1] + 8.0), (CAMP[0] - 6.0, CAMP[1] - 17.0)]

# graded ramps: (x0, z0, y0, x1, z1, y1 or None for the natural ground there, half width)
RAMPS = [(-73.0, 102.0, 1.7, -97.0, 125.0, None, 1.8)]

# flattened pads: (x, z, flat radius, blend radius). The ground is levelled to its height at the centre.
PADS = [
    (CAMP[0], CAMP[1], 10.5, 24.0),
    (LOT[0], LOT[1], 9.0, 18.0),
    (CABIN[0], CABIN[1], 9.0, 18.0),
    (REGISTER[0], REGISTER[1], 3.0, 8.0),
    (SITE3[0], SITE3[1], 6.0, 13.0),
    (OUTHOUSE[0], OUTHOUSE[1], 2.5, 7.0),
    (SITE4[0], SITE4[1], 7.0, 18.0),
    (BOATHOUSE[0], BOATHOUSE[1], 5.5, 10.0),
    (TOWER[0], TOWER[1], 5.0, 12.0),
    (SNARE[0], SNARE[1], 6.0, 14.0),
    (SHED[0], SHED[1], 2.5, 6.0),
]
# pads graded to a chosen height instead of the natural ground at their centre
PAD_Y = {CAMP: 1.55, BOATHOUSE: 1.15}
BRIDGE_C = BRIDGE_X + 3.0 * math.sin(road_z(BRIDGE_X) / 25.0)         # where the road crosses the creek
for _dx in (-9.5, 9.5):                                               # level approaches to the low bridge
    PADS.append((BRIDGE_C + _dx, road_z(BRIDGE_C + _dx), 4.0, 5.5))
    PAD_Y[(BRIDGE_C + _dx, road_z(BRIDGE_C + _dx))] = 12.1

TRAIL = [(-100.0, road_z(-100.0)), (-96.0, -14.0), (-89.0, 4.0), (-78.0, 22.0), (-68.0, 40.0), (-66.0, 60.0),
         (CAMP[0] + 1.0, CAMP[1] - 9.0)]
TOWER_TRAIL = [(CAMP[0] - 1.0, CAMP[1] + 12.0), (-74.0, 103.0), (-96.0, 124.0), (-108.0, 142.0),
               (TOWER[0] + 3.0, TOWER[1] - 5.0)]

# footpaths / spurs off the road: straight segments (x0, z0, x1, z1, half width)
PATHS = [
    # the trail: road -> site 4 -> the culvert -> site 9
    *[(*a, *b, 1.3) for a, b in zip(TRAIL[:-1], TRAIL[1:])],
    *[(*a, *b, 1.0) for a, b in zip(TOWER_TRAIL[:-1], TOWER_TRAIL[1:])],  # site 9 -> the fire tower
    (CAMP[0] + 4.0, CAMP[1] + 6.0, DOCK[0] + 0.5, DOCK_Z, 1.1),         # site 9 -> the dock
    (DOCK[0] - 0.5, DOCK_Z, BOATHOUSE[0], BOATHOUSE[1] - 4.0, 1.1),     # the dock -> the boathouse
    (CABIN[0], road_z(CABIN[0]), CABIN[0], CABIN[1] + 3.6, 1.1),        # road -> cabin porch
    (SITE3[0], road_z(SITE3[0]), SITE3[0], SITE3[1] - 2.0, 1.2),        # road -> site 3
    (OUTHOUSE[0], road_z(OUTHOUSE[0]), OUTHOUSE[0], OUTHOUSE[1] + 1.0, 0.9),
    (REGISTER[0], road_z(REGISTER[0]), REGISTER[0], REGISTER[1] - 0.6, 0.8),
    (LOT[0] - 5.0, LOT[1] - 1.0, LOT[0] + 5.0, LOT[1] - 1.0, 3.8),       # the gravel parking area
]

# clear radius around landmarks for trees (the pads plus a margin)
CLEARINGS = [(CAMP[0], CAMP[1], 17.0), (LOT[0], LOT[1], 13.0), (CABIN[0], CABIN[1], 13.0),
             (REGISTER[0], REGISTER[1], 4.0), (SITE3[0], SITE3[1], 10.0), (OUTHOUSE[0], OUTHOUSE[1], 4.5),
             (SITE4[0], SITE4[1], 9.0), (BOATHOUSE[0], BOATHOUSE[1], 9.0), (TOWER[0], TOWER[1], 13.0),
             (SNARE[0], SNARE[1], 8.0), (SHED[0], SHED[1], 4.0), (DOCK[0], DOCK_Z, 5.0), (CULVERT[0], CULVERT[1], 5.0)]

# ---------------------------------------------------------------------------------- site 9 (ours)
FIRE = (CAMP[0], CAMP[1])
SEAT_W = (CAMP[0] - 2.8, CAMP[1] + 0.4, 1.35)   # the west seat log (x, z, yaw) - Omar sits here
SEAT_E = (CAMP[0] + 2.4, CAMP[1] + 1.6, -0.6)   # the east seat log - Tessa
SEAT_N = (CAMP[0] - 0.3, CAMP[1] + 2.9, 0.05)   # the north seat log - yours: you face the fire and the path
PRYCE_AT_FIRE = (CAMP[0] + 1.0, CAMP[1] + 1.6)  # where he stands when he visits: at your right, a little
                                                 # too close, looking down at you on your log
TENT_OMAR = (CAMP[0] - 5.5, CAMP[1] - 4.0, 0.5)     # orange tent (x, z, yaw)
TENT_TESSA = (CAMP[0] + 5.8, CAMP[1] - 3.2, -0.7)   # green tent
TENT_LEAH = (CAMP[0] + 0.8, CAMP[1] - 6.2, 0.0)     # your tent spot (the entrance faces +z, the fire)
TABLE = (CAMP[0] - 1.5, CAMP[1] + 6.0)
BUNDLE = (CAMP[0] + 3.4, CAMP[1] - 1.4)             # the firewood bundle you brought from home

# dry branches at the forest edge around site 9 (you need BRANCHES_NEEDED); two more are wet
STICKS = [(CAMP[0] - 11.0, CAMP[1] + 6.0), (CAMP[0] - 9.5, CAMP[1] - 8.0), (CAMP[0] - 3.0, CAMP[1] - 13.0),
          (CAMP[0] + 5.5, CAMP[1] - 12.5), (CAMP[0] - 5.0, CAMP[1] + 12.0), (CAMP[0] - 12.5, CAMP[1] - 1.5),
          (CAMP[0] + 7.5, CAMP[1] - 8.0), (CAMP[0] - 8.0, CAMP[1] - 12.0), (CAMP[0] - 13.0, CAMP[1] + 10.0)]
WET_STICKS = [(CAMP[0] + 9.5, CAMP[1] - 3.0), (CAMP[0] + 9.0, CAMP[1] + 9.0)]
BRANCHES_NEEDED = 6
KINDLING_NEEDED = BRANCHES_NEEDED

# Everything you can use, by interaction id (a numbered id such as "stick3" uses its prefix "stick").
#   prompt     the text after "[E]"
#   glow       what lights up when you look at it: "kit" = the campground pieces inside its glow box
#              (level.glow_boxes), "model" = the item's own model, "tent", "person"; None = never glows
#   objective  the objective it counts toward (OBJECTIVES), or None
#   gain       glow strength for this object (default 1)
INTERACTABLES = {
    "pryce":    dict(prompt="Talk to Mr. Pryce", glow="person", objective=None),
    "omar":     dict(prompt="Talk to Omar", glow="person", objective=None),
    "tessa":    dict(prompt="Talk to Tessa", glow="person", objective=None),
    "register": dict(prompt="Sign the register", glow="model", objective=None),
    "notice":   dict(prompt="Read the camp rules", glow="kit", objective=None, gain=0.45),
    "sign":     dict(prompt="Read the sign", glow="kit", objective=None, gain=0.6),
    "tentA":    dict(prompt="Pitch the tent", glow="tent", objective="tents"),
    "tentB":    dict(prompt="Help Omar with his tent", glow="tent", objective="tents"),
    "stick":    dict(prompt="Pick up branch", glow="model", objective="branches", gain=3.0),
    "wet":      dict(prompt="Pick up branch", glow="model", objective=None, gain=3.0),
    "fire":     dict(prompt="Light the campfire", glow="kit", objective=None),
    "feed":     dict(prompt="Put a log on the fire", glow="kit", objective=None),
    "seat":     dict(prompt="Sit down", glow="kit", objective=None),
    "woodpile": dict(prompt="Take firewood", glow="kit", objective=None),
    "door":     dict(prompt="Open the door", glow="kit", objective=None, gain=1.4),
    "tent":     dict(prompt="Go to sleep", glow="tent", objective=None),
    "log":      dict(prompt="Chop a log", glow="model", objective="wood", gain=1.5),
    "fish":     dict(prompt="Cast the line", glow=None, objective="fish"),
    "canoe":    dict(prompt="Get in the canoe", glow="model", objective=None),
}

# Objectives with a counter on the HUD ("Dry branches 2/6"): the label, the interactable that counts and
# how many are needed. The story switches them on by key.
OBJECTIVES = {
    "branches": dict(label="Dry branches", item="stick", need=BRANCHES_NEEDED),
    "tents":    dict(label="Tents", item="tentA", need=2),
    "fish":     dict(label="Fish", item="fish", need=2),
    "wood":     dict(label="Firewood", item="log", need=10),
}


def interactable(iid):
    """The INTERACTABLES entry for an interaction id ("stick3" -> "stick")."""
    if iid in INTERACTABLES:
        return INTERACTABLES[iid]
    base = iid.rstrip("0123456789")
    return INTERACTABLES.get(base)

# where people stand / walk (x, z)
START = (LOT[0] - 0.2, LOT[1] - 2.6, -1.25)          # you: beside the car (x, z, yaw degrees of view)
CAR_ROAD_START = -286.0                              # x where the drive in begins
PRYCE_PORCH = (CABIN[0] + 0.8, CABIN[1] + 4.3)
OMAR_ARRIVE = (LOT[0] + 3.2, LOT[1] - 1.2)
TESSA_ARRIVE = (LOT[0] + 1.6, LOT[1] - 3.4)
