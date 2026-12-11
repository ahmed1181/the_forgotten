"""The player's plane: low-poly box model, movement and drawing."""
import math

from OpenGL.GL import *

import config as C

# face shading for the flat-shaded model: top, bottom, sides, front, back
_SHADE = {"top": 1.0, "bottom": 0.5, "left": 0.78, "right": 0.88, "front": 0.95, "back": 0.7}


def _mul(color, f):
    return (min(1.0, color[0] * f), min(1.0, color[1] * f), min(1.0, color[2] * f))


def _box(x0, x1, y0, y1, z0, z1, color):
    """Axis-aligned box in model space (nose points to -Z). Must be inside glBegin(GL_QUADS)."""
    faces = (
        ("top", ((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1))),
        ("bottom", ((x0, y0, z0), (x0, y0, z1), (x1, y0, z1), (x1, y0, z0))),
        ("left", ((x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1))),
        ("right", ((x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0))),
        ("front", ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))),
        ("back", ((x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1))),
    )
    for name, verts in faces:
        glColor3f(*_mul(color, _SHADE[name]))
        for v in verts:
            glVertex3f(*v)


class Plane:
    def __init__(self):
        body, wing = C.PLANE_BODY_COLOR, C.PLANE_WING_COLOR
        self.model = glGenLists(1)
        glNewList(self.model, GL_COMPILE)
        glBegin(GL_QUADS)
        _box(-0.35, 0.35, -0.35, 0.35, -1.6, 1.5, body)                  # fuselage
        _box(-0.26, 0.26, -0.26, 0.26, -2.0, -1.6, _mul(body, 0.8))      # nose
        _box(-0.25, 0.25, 0.35, 0.62, -0.9, -0.15, C.PLANE_GLASS_COLOR)  # cockpit
        _box(-2.6, 2.6, -0.06, 0.08, -0.65, 0.35, wing)                  # main wing
        _box(-2.6, -2.2, -0.07, 0.09, -0.66, 0.36, body)                 # wing tips
        _box(2.2, 2.6, -0.07, 0.09, -0.66, 0.36, body)
        _box(-1.05, 1.05, 0.05, 0.15, 1.0, 1.45, wing)                   # tail plane
        _box(-0.05, 0.05, 0.35, 1.25, 0.95, 1.5, wing)                   # tail fin
        _box(-0.06, 0.06, 1.0, 1.26, 1.15, 1.51, body)                   # fin tip
        glEnd()
        glEndList()

        self.prop = glGenLists(1)
        glNewList(self.prop, GL_COMPILE)
        glBegin(GL_QUADS)
        _box(-0.95, 0.95, -0.08, 0.08, -0.03, 0.03, C.PLANE_PROP_COLOR)
        _box(-0.1, 0.1, -0.1, 0.1, -0.12, 0.03, _mul(C.PLANE_BODY_COLOR, 0.6))
        glEnd()
        glEndList()
        self.reset()

    def reset(self):
        self.x = 0.0
        self.y = C.START_HEIGHT
        self.dist = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.base_speed = C.FORWARD_SPEED_START
        self.speed = self.base_speed
        self.roll = 0.0
        self.pitch = 0.0
        self.prop_angle = 0.0
        self.boosting = False

    def update(self, dt, roll, pitch, boost):
        """roll/pitch are controller angles in degrees (+roll = bank right, +pitch = nose up)."""
        self.base_speed = min(C.FORWARD_SPEED_MAX, self.base_speed + C.SPEED_INCREASE_PER_SEC * dt)
        self.boosting = boost
        self.speed = self.base_speed * (C.BOOST_MULTIPLIER if boost else 1.0)
        self.dist += self.speed * dt
        # the tilt sets a target sideways/vertical SPEED; the actual speed eases towards it
        target_vx = roll / C.MAX_ANGLE_DEG * C.LATERAL_SPEED
        target_vy = pitch / C.MAX_ANGLE_DEG * C.CLIMB_SPEED
        k = 1.0 - math.exp(-C.VELOCITY_RESPONSE * dt)
        self.vx += (target_vx - self.vx) * k
        self.vy += (target_vy - self.vy) * k
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.y > C.MAX_HEIGHT:
            self.y = C.MAX_HEIGHT
            self.vy = min(self.vy, 0.0)
        self.roll = roll
        self.pitch = pitch
        self.prop_angle = (self.prop_angle + dt * 1800.0) % 360.0

    def draw(self):
        glPushMatrix()
        glTranslatef(self.x, self.y, -self.dist)
        glRotatef(-self.roll * C.VISUAL_YAW_SCALE, 0, 1, 0)
        glRotatef(self.pitch * C.VISUAL_PITCH_SCALE, 1, 0, 0)
        glRotatef(-self.roll, 0, 0, 1)
        glCallList(self.model)
        glTranslatef(0, 0, -2.05)
        glRotatef(self.prop_angle, 0, 0, 1)
        glCallList(self.prop)
        glPopMatrix()

    def draw_shadow(self):
        """Soft dark ellipse on the ground below the plane - helps judge height."""
        ground = C.SIDEWALK_HEIGHT if abs(self.x) > C.ROAD_HALF_WIDTH else 0.0
        alpha = max(0.08, 0.45 - self.y * 0.012)
        rx = 2.6 * max(0.4, math.cos(math.radians(self.roll)))
        rz = 1.8
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glBegin(GL_TRIANGLE_FAN)
        glColor4f(0.05, 0.03, 0.1, alpha)
        glVertex3f(self.x, ground + 0.08, -self.dist)
        glColor4f(0.05, 0.03, 0.1, 0.0)
        for i in range(25):
            a = 2 * math.pi * i / 24
            glVertex3f(self.x + math.cos(a) * rx, ground + 0.08, -self.dist + math.sin(a) * rz)
        glEnd()
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)
