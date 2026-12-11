"""Placement check for the hidden stalker's 12 opportunities (Episode 1).

    py tools/stalker_report.py            the table
    py tools/stalker_report.py --clips    also the night-5 recording: each camera's clip window

For every opportunity it stands a viewer on a grid of spots inside the trigger area (or drives the
road, or uses each camera) and asks the real game code (game/stalker.py) whether there is cover in
range where he can stand with only the pose's share of him in sight, and whether his room's draw
bucket would really be drawn from there. No window opens; no GPU needed.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402

from game import config as C  # noqa: E402
from game.world import World, YARD_ID  # noqa: E402
from game.episodes import house_sitter_layout as L  # noqa: E402
from game.episodes import house_sitter_nights as N  # noqa: E402
from game.stalker import Stalker  # noqa: E402
from game.cameras import Cameras  # noqa: E402

OUTSIDE_VIEW = 6.0


def drawn_from(w, room, eye, keep=()):
    """The buckets Game._build_draws would draw from here (rooms seen from the yard: within 6 m)."""
    vis = w.visible_rooms(room)
    if room in (None, YARD_ID):
        def near(rid):
            if rid not in w.rooms or rid in keep:
                return True
            x0, z0, x1, z1 = w.rooms[rid].rect
            dx = max(x0 - eye[0], 0.0, eye[0] - x1)
            dz = max(z0 - eye[2], 0.0, eye[2] - z1)
            return dx * dx + dz * dz < OUTSIDE_VIEW ** 2
        vis = {r for r in vis if near(r)}
    return set(vis)


def viewers(w, opp):
    """(eye, front, level, room) spots to test for an opportunity."""
    out = []
    lvl = opp.get("level", 0)
    if opp.get("when") == "driving":
        z = L.STYLE["road_z"] + 1.6
        x0, _, x1, _ = opp["region"]
        for x in np.arange(max(x0, -150.0), min(x1, 150.0), 10.0):
            for sx in (1.0, -1.0):
                out.append((np.array([x, 1.25, z if sx > 0 else z - 3.2]), np.array([sx, -0.03, 0.0]), 0, YARD_ID))
        return out
    if "rooms" in opp:
        rects = [w.rooms[r].rect for r in opp["rooms"]]
        step = 1.2
    else:
        rects = [opp["region"]]
        step = 3.0
    for x0, z0, x1, z1 in rects:
        for x in np.arange(x0 + 0.6, x1 - 0.4, step):
            for z in np.arange(z0 + 0.6, z1 - 0.4, step):
                if not w.segment_clear(lvl, (x, z), (x + 0.01, z), 0.25):
                    continue
                room = w.room_at(x, z, lvl)
                if "rooms" in opp and room not in opp["rooms"]:
                    continue
                for a in range(0, 360, 45):
                    f = np.array([math.cos(math.radians(a)), 0.0, math.sin(math.radians(a))])
                    out.append((np.array([x, C.LEVEL_Y[lvl] + 1.6, z]), f, lvl, room))
    return out


def check(w, st, opp, cams):
    if opp.get("viewer") == "mark":
        m = opp["mark"]
        x, y, z = m["pos"]
        hits, dists = 0, []
        r = w.rooms[m["room"]]
        for px in np.arange(r.rect[0] + 0.5, r.rect[2], 0.8):
            for pz in np.arange(r.rect[1] + 0.5, r.rect[3], 0.8):
                if not w.segment_clear(m["level"], (px, pz), (px + 0.01, pz), 0.25):
                    continue
                eye = np.array([px, C.LEVEL_Y[m["level"]] + 1.6, pz])
                d = float(np.linalg.norm(eye - np.array([x, y, z])))
                if d < m.get("range", 4.0) and st.seer.clear(eye, m["level"], np.array([[x, y, z]]), m["level"])[0]:
                    hits += 1
                    dists.append(d)
        ok = hits > 0
        return dict(spots=hits, ok=hits, near=min(dists) if dists else 0, far=max(dists) if dists else 0,
                    covers=1, drawn=True, verdict="OK" if ok else "FIX: the print cannot be seen")
    if opp.get("viewer") == "camera":
        spots = [(cams.pose(mid)[0], cams.pose(mid)[1], cams.pose(mid)[2], cams.pose(mid)[3]) for mid in cams.order]
    else:
        spots = viewers(w, opp)
    ok_spots, dists, cover_names, drawn_any, total = 0, [], set(), False, 0
    for eye, front, lvl, room in spots:
        total += 1
        found = False
        for ci in st._candidates(dict(opp, cone=180.0) if opp.get("viewer") != "camera" else opp, eye, front, lvl)[:12]:
            cov = st.covers[ci]
            fit = st.fit(cov, eye, lvl, opp.get("pose", "peek"), need_hidden=opp.get("viewer") != "camera")
            if fit is None:
                continue
            P = fit[0]
            bucket = w.room_at(P[0], P[1], cov.level)
            drawn = bucket in drawn_from(w, room, eye, opp.get("keep", ()))
            if not drawn:
                continue
            drawn_any = True
            found = True
            dists.append(math.hypot(P[0] - eye[0], P[1] - eye[2]))
            cover_names.add(cov.name.split(":")[0] + ":" + cov.name.split(":")[1])
            break
        ok_spots += found
    share = ok_spots / max(total, 1)
    verdict = "OK" if share >= 0.25 else ("WEAK" if ok_spots else "FIX: no cover he can use")
    return dict(spots=total, ok=ok_spots, near=min(dists) if dists else 0.0, far=max(dists) if dists else 0.0,
                covers=len(cover_names), drawn=drawn_any, verdict=verdict)


def main():
    w = World(L)
    st = Stalker(w, N.SIGHTINGS)
    cams = Cameras(w, N.MOUNTS, N.CLIPS)
    print(f"covers: {len(st.covers)}  (" + ", ".join(f"{k} {int(np.sum(st.ckind == k))}" for k in
                                                     ("trunk", "corner", "car", "jamb", "window", "stairtop", "dark")) + ")")
    print(f"{'id':<17}{'night':>5}  {'spots':>5} {'with cover':>10}  {'near':>5} {'far':>5}  {'drawn':>5}  verdict")
    for opp in N.SIGHTINGS:
        r = check(w, st, opp, cams)
        print(f"{opp['id']:<17}{opp['night']:>5}  {r['spots']:>5} {r['ok']:>10}  {r['near']:5.1f} {r['far']:5.1f}  "
              f"{'yes' if r['drawn'] else 'NO':>5}  {r['verdict']}")
    if "--clips" in sys.argv:
        cams.record()
        print(f"\nnight-5 recording: {len(cams.log)} poses, {cams.log[-1][0]:.1f} s; doors opened: {cams.door_times}")
        for cid, c in cams.clips.items():
            t0 = c["start"]
            h, m, s = c["time"]
            clock = h * 3600 + m * 60 + s + int(t0)
            print(f"  {cid:<14} {clock // 3600}:{clock // 60 % 60:02d}:{clock % 60:02d}  starts {t0:5.1f} s  "
                  f"length {c['length']:4.1f} s")


if __name__ == "__main__":
    main()
