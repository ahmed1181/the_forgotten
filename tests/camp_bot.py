"""A robot that plays THE LAST CAMPFIRE against the fake GL (not a test itself: test_campfire.py uses it).

It answers dialogue, goes where the script wants (`ep.goal`), and uses the interaction points for real:
it stands next to one, looks at it, and fails if the game does not then offer it.
"""
import math

import fakes


def make_game():
    fglfw, fgl = fakes.install(10_000_000, {}, legacy=False)
    from game.game import Game
    return Game(), fglfw, fgl


# points the robot leaves alone unless a test asks for them
OPTIONAL = {"corner", "tracks", "tracks2", "radio", "shelf", "wire", "shed", "notice", "sign", "front", "wedding", "drawer",
            "register", "bandage", "rail2"}
NEEDS = {"2b": {"rail"}, "4": {"radio", "shelf"}, "8": {"drawer"}}


L_DOCK = (-62.5, 98.0)


class Bot:
    def __init__(self, g, fk, choices=None, night5="A", take=(), render_every=240, stop_for_tessa=False):
        self.g, self.fk, self.ep = g, fk, g.campfire
        self.choices = choices or {}
        self.night5, self.take = night5, set(take)
        self.render_every = render_every
        self.stop_for_tessa = stop_for_tessa
        self.n = 0
        self.sounds = set()
        self.seen = []                    # segments, in order
        self.scares = 0
        self.still = self.busy = 0
        real = self.ep.scare

        def scare(*a, **k):
            self.scares += 1
            real(*a, **k)
        self.ep.scare = scare

    def frame(self, *keys):
        g, fk = self.g, self.fk
        if keys:
            fk.press(*keys)
        fk.poll_events()
        g.input.update()
        g.dt = 1 / 30
        g.time += g.dt
        g.update(g.dt)
        self.n += 1
        if self.render_every and self.n % self.render_every == 0:
            g.render()
        if keys:
            fk.release(*keys)
        fk.frame += 1
        if not self.seen or self.seen[-1] != self.ep.seg:
            self.seen.append(self.ep.seg)

    def tap(self, *keys):
        self.frame(*keys)
        self.frame()

    # ---- one decision
    def act(self):
        ep = self.ep
        self.still += 1
        if ep.mode == "dialogue" or ep.mode == "page":
            self.still = 0
            return self.tap("E")
        if ep.mode == "choice":
            self.still = 0
            self.asked = getattr(self, "asked", 0) + 1
            n = len(ep.choice[1])
            return self.tap(str(1 + (self.asked % n if ep.choice[3] == "4.read" else self.choices.get(ep.choice[3], 0))))
        if ep.mode != "play" or ep.dying >= 0.0:
            return self.frame()
        if ep.grab is not None:
            return self.tap("E")
        if self.busy > 0:
            self.busy -= 1
            return self.frame()
        a = ep.activity
        if a is not None and a.kind == "drive":
            from game.campfire import layout as L
            if self.stop_for_tessa and ep.seg == "A" and ep.tessa.visible and a.x - ep.tessa.x < 23.0:
                return self.frame("S")
            x = a.x + a.dir * 9.0                             # aim down the middle of the road
            da = (math.atan2(x - a.x, L.road_z(x) - a.z) - a.yaw + math.pi) % (2 * math.pi) - math.pi
            keys = (["W"] if a.v < 9.0 else []) + (["A"] if da > 0.04 else ["D"] if da < -0.04 else [])
            return self.frame(*keys)
        if a is not None and a.kind == "canoe":
            if not a.done:
                want = math.atan2(a.target[0] - a.x, a.target[1] - a.z)
                da = (want - a.yaw + math.pi) % (2 * math.pi) - math.pi
                return self.frame("W", "A") if da > 0.1 else self.frame("W", "D") if da < -0.1 else self.frame("W")
            return self.frame()
        if a is not None and a.kind == "fish":
            if a.state in ("idle", "bite") and "fish" in ep.points:
                return self.use("fish")
            return self.frame()
        if ep.hidden:
            return self.frame("SPACE")
        if ep.goal is not None:
            x, z, r = ep.goal
            if ep.player.distance(x, z) >= r:
                return self.go(x, z)
        if ep.seg in ("9", "9b") and hasattr(ep, "night"):
            return self.last_night()
        if ep.seg == "8" and "seat" in ep.points and not ({"cable", "car", "fuel"} & set(ep.points)):
            return self.use("seat")
        for iid in list(ep.points):
            if iid in OPTIONAL and iid not in NEEDS.get(ep.seg, ()) and iid not in self.take:
                if not (iid == "register" and ep.obj in ("register", "register10", "sign") or iid == "register" and ep.seg == "E"):
                    continue
            if iid.startswith("wet") or iid == "register" and ep.seg in ("5", "5b") and "register" not in self.take:
                continue
            if iid == "seat" and ep.seg == "8":
                continue
            return self.use(iid)
        return self.frame()

    def last_night(self):
        ep, N = self.ep, self.ep.night
        pts = ep.points
        if self.night5 == "E" and "water" in pts:
            return self.use("water")
        if self.night5 == "C" and "climb" in pts and N["min"] > 60:
            return self.use("climb")
        if self.night5 == "D" and "canoe" in pts and N["min"] > 60:
            return self.use("canoe")
        if N["carry"] or N["fuel"] < 0.5 and N["logs"] > 0:
            return self.use("feed")
        if self.night5 != "burn" and "woodpile" in pts and N["logs"] == 0:
            self.use("woodpile")
            p = ep.player                                     # carry them out along the dock
            p.place(L_DOCK[0] + 3.0, L_DOCK[1])
            self.busy = 120
            return
        if "car" in pts:
            return self.use("car")
        if "feed" not in pts and "canoe" in pts:
            return self.use("canoe")
        from game.campfire import layout as L
        if ep.player.distance(*L.CAMP) > 9.0:
            return self.go(L.CAMP[0] + 2.0, L.CAMP[1] - 3.0)
        return self.frame()

    def go(self, x, z):
        """Run (well: skip) toward a place."""
        p = self.ep.player
        d = p.distance(x, z)
        k = min(1.0, 3.0 / max(d, 1e-6))
        p.place(p.x + (x - p.x) * k, p.z + (z - p.z) * k)
        p.face(x, z)
        self.frame()

    def use(self, iid):
        ep = self.ep
        it = ep.points[iid]
        p = ep.player
        for k in range(26):
            pos = it.pos() if callable(it.pos) else it.pos
            if ep.control == "walk" and not p.frozen and iid not in ("tentdoor", "flare", "photo"):
                a = (k % 13) * 2 * math.pi / 13
                r = min(it.reach * 0.62, 1.7) if k < 13 else min(it.reach * 0.3, 0.8)
                x, z = pos[0] + math.sin(a) * r, pos[2] + math.cos(a) * r
                high = pos[1] if pos[1] - ep.world.level.gy(x, z) > 5.0 else None
                p.place(x, z, y=ep.world.level.tower_top if high else None)
                if ep.world.collide(x, z, 0.25)[2] and not high or not high and p.y < -0.6:
                    continue
                e = ep.eye()
                if abs(pos[1] - e[1]) > it.reach:
                    continue
                p.yaw = (180.0 - math.degrees(math.atan2(pos[0] - x, pos[2] - z))) % 360.0
                p.pitch = math.degrees(math.atan2(pos[1] - e[1], math.hypot(pos[0] - x, pos[2] - z)))
            f = ep._find_focus()
            if f is not None and f.id == iid:
                break
        else:
            raise AssertionError(f"{ep.seg}: cannot look at {iid} at {pos} (player {p.x:.1f} {p.y:.1f} {p.z:.1f})")
        if it.hold > 0.0:
            for _ in range(int(it.hold * 30) + 4):
                if iid not in ep.points or ep.mode != "play":
                    break
                self.frame("E")
        else:
            self.tap("E")
        self.still = 0

    def play(self, until, limit=60000):
        """Play until `until()` is true or the episode ends."""
        ep = self.ep
        for _ in range(limit):
            if until() or ep.mode == "end":
                return self
            self.act()
            if self.still > 4500:
                raise AssertionError(f"stuck in segment {ep.seg}: mode {ep.mode}, points {list(ep.points)}, goal {ep.goal}, "
                                     f"obj {ep.obj}, script {ep.script and ep.script.gi_yieldfrom or ep.script}, wait {ep.wait}")
        raise AssertionError(f"never got there (segment {ep.seg}, points {list(ep.points)}, obj {ep.obj})")
