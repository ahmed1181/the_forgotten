"""Headless tests for the house: layout validity, connectivity, doors, stairs, picking."""
import math
import os
import sys
import unittest
from collections import deque

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game import config as C, layout            # noqa: E402
from game.entities import Player                # noqa: E402
from game.world import World, YARD_ID           # noqa: E402

DT = 1 / 60
GRID = 0.15
RADIUS = C.PLAYER_RADIUS


def flood(world, start, closed_doors=(), extent=(-3.0, -3.0, 31.0, 30.0)):
    """Flood fill over (ix, iz, level) at GRID resolution; staircases switch levels."""
    x0, z0, x1, z1 = extent
    xs = np.arange(x0, x1, GRID)
    zs = np.arange(z0, z1, GRID)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    masks = {lvl: world.blocked_mask(lvl, X, Z, RADIUS, closed_doors) for lvl in C.LEVEL_Y}
    sx, sz, slvl = start
    s = (int((sx - x0) / GRID), int((sz - z0) / GRID), slvl)
    seen = {s}
    queue = deque([s])
    while queue:
        ix, iz, lvl = queue.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = ix + dx, iz + dz
            if not (0 <= nx < len(xs) and 0 <= nz < len(zs)):
                continue
            _, nlvl = world.surface(xs[nx], zs[nz], lvl)
            if masks[nlvl][nx, nz] or (nx, nz, nlvl) in seen:
                continue
            seen.add((nx, nz, nlvl))
            queue.append((nx, nz, nlvl))
    return seen, xs, zs


def reaches(seen, xs, zs, x, z, level, tol=0.9):
    ix, iz = int((x - xs[0]) / GRID), int((z - zs[0]) / GRID)
    r = int(tol / GRID)
    return any((ix + a, iz + b, level) in seen
               for a in range(-r, r + 1) for b in range(-r, r + 1))


class LayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = World()

    def test_every_room_has_a_name_and_unique_id(self):
        ids = [r["id"] for r in layout.ROOMS]
        self.assertEqual(len(ids), len(set(ids)))
        for r in layout.ROOMS:
            self.assertTrue(r["name"].strip())

    def test_rooms_do_not_overlap_on_a_level(self):
        rs = self.world.room_list
        for i, a in enumerate(rs):
            for b in rs[i + 1:]:
                if a.level != b.level:
                    continue
                ax0, az0, ax1, az1 = a.rect
                bx0, bz0, bx1, bz1 = b.rect
                overlap = min(ax1, bx1) - max(ax0, bx0) > 1e-6 and min(az1, bz1) - max(az0, bz0) > 1e-6
                self.assertFalse(overlap, f"{a.id} overlaps {b.id}")

    def test_every_door_sits_on_a_shared_wall(self):
        for d in self.world.doors:
            for rid in (d.a, d.b):
                if rid == YARD_ID:
                    continue
                x0, z0, x1, z1 = self.world.rooms[rid].rect
                coord, along = (d.z, d.x) if d.axis == "x" else (d.x, d.z)
                edges = (z0, z1) if d.axis == "x" else (x0, x1)
                span = (x0, x1) if d.axis == "x" else (z0, z1)
                self.assertTrue(any(abs(coord - e) < 1e-6 for e in edges), f"{d.id}/{rid} not on an edge")
                self.assertTrue(span[0] + 0.7 <= along <= span[1] - 0.7, f"{d.id}/{rid} too close to a corner")

    def test_start_position_free(self):
        x, z = self.world.player_start
        self.assertFalse(self.world.blocked(x, z, RADIUS, 0))

    def test_furniture_does_not_block_doorways(self):
        for d in self.world.doors:
            for off in (-0.9, 0.9):
                px = d.x + (off if d.axis == "z" else 0)
                pz = d.z + (off if d.axis == "x" else 0)
                lvl = d.level
                if d.axis == "x":
                    pts = [(d.x, d.z + off)]
                else:
                    pts = [(d.x + off, d.z)]
                for x, z in pts:
                    self.assertFalse(self.world.blocked(x, z, RADIUS, lvl, ignore_doors=True),
                                     f"furniture blocks {d.id} at ({x:.1f},{z:.1f})")

    def test_meshes_and_lights_exist(self):
        self.assertGreater(len(self.world.meshes), 10)
        self.assertGreaterEqual(len(self.world.lights), 12)
        for bucket, mats in self.world.meshes.items():
            for mat, verts in mats.items():
                self.assertEqual(verts.shape[1], 9)
                self.assertEqual(len(verts) % 3, 0)          # whole triangles (boxes + .obj models)
                self.assertTrue(np.isfinite(verts).all(), (bucket, mat))

    def test_all_materials_exist(self):
        from game import textures
        used = {m for mats in self.world.meshes.values() for m in mats}
        used |= {o["material"] for objs in self.world.static_objects.values() for o in objs}
        self.assertTrue(used <= set(textures.MATERIALS), used - set(textures.MATERIALS))

    def test_object_space_materials_are_never_batched(self):
        from game import textures
        for bucket, mats in self.world.meshes.items():
            for m in mats:
                # modes 1/2 need per-box local coordinates; 0 (world), 3 (unlit sky) and 4 (unlit glow,
                # e.g. the lantern model's globe) batch fine
                self.assertIn(textures.MATERIALS[m]["mode"], (0, 3, 4), f"{m} in {bucket} batch")
        paintings = [o for objs in self.world.static_objects.values() for o in objs
                     if o["material"].startswith("painting")]
        self.assertGreaterEqual(len(paintings), 12)


class ConnectivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = World()
        sx, sz = cls.world.player_start
        # all doors open: the whole house, yard and gate must be reachable
        cls.all_open = flood(cls.world, (sx, sz, 0))

    def test_every_room_reachable(self):
        seen, xs, zs = self.all_open
        for r in self.world.room_list:
            cx, cz = r.center
            # nearest free spot to the centre (furniture may sit exactly there)
            ok = any(reaches(seen, xs, zs, cx + dx, cz + dz, r.level, 0.3)
                     for dx in (-1.5, -0.75, 0, 0.75, 1.5) for dz in (-1.5, -0.75, 0, 0.75, 1.5))
            self.assertTrue(ok, f"room {r.id} unreachable")

    def test_items_and_gate_reachable(self):
        seen, xs, zs = self.all_open
        for it in self.world.items:
            self.assertTrue(reaches(seen, xs, zs, it.pos[0], it.pos[2], self.world.rooms[it.room].level, 1.2),
                            f"{it.id} unreachable")
        self.assertTrue(reaches(seen, xs, zs, 10.0, 26.0, 0, 0.5), "gate unreachable")

    def test_quest_order_is_solvable(self):
        sx, sz = self.world.player_start
        locked = ("front", "kitchen_pantry", "garage_door")
        seen, xs, zs = flood(self.world, (sx, sz, 0), closed_doors=locked)
        pk = self.world.items[0]
        fk = self.world.items[1]
        self.assertEqual(pk.id, "pantry_key")
        self.assertTrue(reaches(seen, xs, zs, pk.pos[0], pk.pos[2], 1, 1.2), "pantry key behind a locked door")
        self.assertFalse(reaches(seen, xs, zs, fk.pos[0], fk.pos[2], -1, 1.2), "front key reachable too early")
        seen2, xs2, zs2 = flood(self.world, (sx, sz, 0), closed_doors=("front", "garage_door"))
        self.assertTrue(reaches(seen2, xs2, zs2, fk.pos[0], fk.pos[2], -1, 1.2), "front key unreachable")
        self.assertFalse(reaches(seen2, xs2, zs2, 10.0, 26.0, 0, 0.5), "gate reachable before unlocking")


class PhaseTwoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = World()

    def test_new_rooms_exist_with_names(self):
        for rid, name in (("garage", "GARAGE"), ("sewing", "SEWING ROOM"), ("attic", "ATTIC"),
                          ("greenhouse", "GREENHOUSE"), ("shed", "TOOL SHED")):
            self.assertEqual(self.world.room_name(rid), name)
        self.assertGreaterEqual(len(self.world.rooms), 18)

    def test_four_levels(self):
        levels = {r.level for r in self.world.room_list}
        self.assertEqual(levels, {-1, 0, 1, 2})

    def test_victims_and_blood(self):
        bodies = [e for r in layout.ROOMS for e in r["furniture"] if e[0] == "body"]
        self.assertGreaterEqual(len(bodies), 7)
        self.assertGreaterEqual(sum(len(v) for v in self.world.static_decals.values()), 15)
        for decals in self.world.static_decals.values():
            for d in decals:
                self.assertTrue(d["material"].startswith("blood"))

    def test_blood_is_never_batched(self):
        for bucket, mats in self.world.meshes.items():
            self.assertFalse([m for m in mats if m.startswith("blood")], bucket)

    def test_every_room_has_clutter_or_furniture(self):
        for r in layout.ROOMS:
            self.assertGreaterEqual(len(r["furniture"]), 4, r["id"])

    def test_sky_and_forest_exist(self):
        yard = self.world.meshes["yard"]
        self.assertIn("sky", yard)
        self.assertGreaterEqual(len(yard["sky"]) // 36, 280)
        self.assertGreaterEqual(len(yard["bark"]) // 36, 200)

    def test_yard_props(self):
        kinds = [p[0] for p in layout.YARD_PROPS]
        for k in ("grave", "bush", "log", "well", "mailbox"):
            self.assertIn(k, kinds)

    def test_garage_door_is_tall_and_locked(self):
        d = next(d for d in self.world.doors if d.id == "garage_door")
        self.assertGreater(d.height, 2.3)
        self.assertGreater(d.width, 3.0)
        self.assertTrue(d.locked)

    def test_attic_is_reachable_from_the_start(self):
        sx, sz = self.world.player_start
        seen, xs, zs = flood(self.world, (sx, sz, 0))
        self.assertTrue(reaches(seen, xs, zs, 10.0, 8.0, 2, 0.6), "attic unreachable")
        self.assertTrue(reaches(seen, xs, zs, 9.0, 13.0, 1, 0.6), "sewing room unreachable")
        self.assertTrue(reaches(seen, xs, zs, 15.5, 1.6, 0, 0.5), "greenhouse unreachable")
        self.assertTrue(reaches(seen, xs, zs, 24.0, 5.0, 0, 0.5), "shed unreachable")
        self.assertTrue(reaches(seen, xs, zs, 22.0, 14.5, 0, 0.6), "garage unreachable")


class DoorTests(unittest.TestCase):
    def setUp(self):
        self.world = World()

    def test_closed_door_blocks_and_open_door_does_not(self):
        d = next(d for d in self.world.doors if d.id == "ent_living")
        self.assertTrue(self.world.blocked(d.x, d.z, RADIUS, 0))
        d.target = math.pi / 2
        for _ in range(60):
            self.world.update(DT)
        self.assertAlmostEqual(d.angle, math.pi / 2, places=3)
        self.assertFalse(self.world.blocked(d.x, d.z, RADIUS, 0))

    def test_visibility_follows_open_doors(self):
        vis = self.world.visible_rooms("entrance")
        self.assertIn("mainhall", vis)                 # archway is always open
        self.assertNotIn("living", vis)                # closed door hides the room
        door = next(d for d in self.world.doors if d.id == "ent_living")
        door.target, door.angle = math.pi / 2, math.pi / 2
        self.assertIn("living", self.world.visible_rooms("entrance"))

    def test_stairs_link_floors(self):
        self.assertIn("uphall", self.world.links("mainhall"))
        self.assertIn("cellar", self.world.links("pantry"))

    def test_leaf_geometry_is_valid(self):
        for d in self.world.doors:
            if d.kind != "door":
                continue
            for a in (0.0, math.pi / 4, math.pi / 2):
                d.angle = a
                obj = d.leaf_object()
                self.assertTrue(np.isfinite(obj["model"]).all())
            d.angle = 0.0
            m = d.leaf_object()["model"]
            self.assertAlmostEqual(float(m[0, 3]), d.x, delta=0.05)
            self.assertAlmostEqual(float(m[2, 3]), d.z, delta=0.05)


class PlayerHouseTests(unittest.TestCase):
    def setUp(self):
        self.world = World()
        self.p = Player(self.world.player_start)

    def walk(self, seconds, forward=1, strafe=0, sprint=False):
        for _ in range(int(seconds / DT)):
            self.p.update(DT, forward, strafe, sprint, self.world)

    def test_cannot_walk_through_closed_front_door(self):
        self.p.position[0], self.p.position[2] = 10.0, 14.5
        self.p.yaw = 90.0
        self.p.refresh_direction()                     # face south toward the door
        self.walk(3.0)
        self.assertLess(float(self.p.position[2]), 16.0)

    def test_climb_stairs_to_upper_floor(self):
        p, w = self.p, self.world
        p.position[0], p.position[2] = 7.9, 10.45      # on the landing south of the staircase
        p.yaw = -90.0
        p.refresh_direction()
        self.walk(6.0)
        self.assertEqual(p.level, 1)
        self.assertAlmostEqual(p.foot_y, 3.0, delta=0.1)
        self.assertLess(float(p.position[2]), 5.4)

    def test_cannot_step_into_stairwell_from_upstairs(self):
        p = self.p
        p.level, p.foot_y = 1, 3.0
        p.position[0], p.position[1], p.position[2] = 10.0, 3.0 + C.PLAYER_HEIGHT, 8.0
        p.yaw = 180.0
        p.refresh_direction()                          # walk west toward the rail
        self.walk(3.0)
        self.assertEqual(p.level, 1)
        self.assertGreater(float(p.position[0]), 8.5)

    def test_cellar_stairs_go_down(self):
        p = self.p
        p.position[0], p.position[2] = 0.55, 2.0       # in the pantry, west of the stairwell
        p.yaw, p.pitch = -90.0, 0.0
        p.refresh_direction()
        self.walk(1.0, forward=1)                      # north to the landing (0.55, ~1.0)
        p.yaw = 0.0
        p.refresh_direction()                          # face east, down the stairs
        self.walk(5.0)
        self.assertEqual(p.level, -1)
        self.assertAlmostEqual(p.foot_y, -3.0, delta=0.1)

    def test_climb_attic_stairs(self):
        p = self.p
        p.level, p.foot_y = 1, 3.0
        p.position[0], p.position[2] = 7.55, 15.1      # in the sewing room, west of the attic stairs
        p.position[1] = 3.0 + C.PLAYER_HEIGHT
        p.yaw, p.pitch = 0.0, 0.0
        p.refresh_direction()                          # face east, up the stairs
        self.walk(6.0)
        self.assertEqual(p.level, 2)
        self.assertAlmostEqual(p.foot_y, 6.0, delta=0.1)

    def test_room_names(self):
        w = self.world
        self.assertEqual(w.room_at(10, 13, 0), "entrance")
        self.assertEqual(w.room_at(3, 6, 0), "kitchen")
        self.assertEqual(w.room_at(17, 6, 1), "master")
        self.assertEqual(w.room_at(-5, -5, 0), YARD_ID)
        self.assertEqual(w.room_name("children"), "CHILDREN'S ROOM")

    def test_pick_door_and_key(self):
        w = self.world
        door = next(d for d in w.doors if d.id == "ent_living")
        hit = w.pick((door.x + 1.2, 1.6, door.z), (-1, 0, 0), 0)
        self.assertIsNotNone(hit)
        self.assertEqual(hit[0], "door")
        key = w.items[0]
        eye = (key.pos[0] + 0.1, 1.5, key.pos[2] + 0.8)
        direction = np.array(key.pos) - np.array(eye)
        direction /= np.linalg.norm(direction)
        hit = w.pick(eye, direction, 1)
        self.assertIsNotNone(hit)
        self.assertEqual(hit[1].id, "pantry_key")

    def test_walls_block_picking(self):
        w = self.world
        door = next(d for d in w.doors if d.id == "ent_living")
        # looking at the door from the main hall through the solid wall: nothing
        self.assertIsNone(w.pick((10.0, 1.6, 8.0), (-1, 0, 0.5), 0, max_dist=10))

    def test_footstep_kinds(self):
        w = self.world
        self.assertEqual(w.footstep_kind(3, 6, 0), "tile")
        self.assertEqual(w.footstep_kind(10, 13, 0), "wood")
        self.assertEqual(w.footstep_kind(7.8, 8.0, 0), "stairs")
        self.assertEqual(w.footstep_kind(-5, -5, 0), "dirt")


if __name__ == "__main__":
    unittest.main()
