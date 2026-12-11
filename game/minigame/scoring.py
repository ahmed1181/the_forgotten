"""Points, combo, accuracy, end-of-level bonuses and stars."""
from .. import config as C
from . import art


def ring_points(zone_code):
    """Points for a zone code from art.zone (miss = 0)."""
    name = art.ZONE_NAMES.get(zone_code, "miss")
    return C.GALLERY["points"].get(name, 0)


class Score:
    """One level's score sheet (the run total lives in the gallery)."""

    def __init__(self):
        self.points = 0
        self.streak = 0              # consecutive hits
        self.best_streak = 0
        self.shots = 0
        self.hits = 0
        self.decoys = 0
        self.bonuses = 0

    @property
    def multiplier(self):
        return max(1, min(C.GALLERY["combo_max"], self.streak))

    @property
    def accuracy(self):
        return self.hits / self.shots if self.shots else 0.0

    def shot(self):
        self.shots += 1

    def hit(self, zone_code):
        """A scoring hit. Returns (points gained, multiplier used, combo went up)."""
        before = self.multiplier
        self.hits += 1
        self.streak += 1
        self.best_streak = max(self.best_streak, self.streak)
        mult = self.multiplier
        gained = ring_points(zone_code) * mult
        self.points += gained
        return gained, mult, mult > before

    def miss(self):
        self.streak = 0

    def decoy(self):
        """Shot a 'do not shoot' target: a penalty and the combo is gone."""
        self.decoys += 1
        self.streak = 0
        pen = C.GALLERY["decoy_penalty"]
        self.points -= pen
        return -pen

    def bonus_hit(self):
        """The bonus star counts as a hit for accuracy but does not touch the combo."""
        self.hits += 1
        self.bonuses += 1

    def end_bonuses(self, elapsed, par):
        """(speed bonus, accuracy bonus) at the end of a cleared level."""
        G = C.GALLERY
        speed = int(max(0.0, par - elapsed) * G["speed_bonus"])
        acc = int(self.accuracy * G["accuracy_bonus"])
        return speed, acc

    def stars(self):
        two, three = C.GALLERY["stars"]
        a = self.accuracy
        return 3 if a >= three and not self.decoys else 2 if a >= two else 1
