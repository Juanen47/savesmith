"""Experience -> level data measured on a PS5 (base level, without bonuses), and the values the editor writes.

Skills: (xp, level) from save396 (original) and test02. Level 30 is the cap; 1.8M already shows 30.
Attributes: same, cap not reached yet (2.2M showed 28).
"""
SKILL_POINTS = [
    (26176, 6), (142056, 9), (218816, 11), (292416, 12), (358130, 13), (362214, 13), (409591, 14),
    (508767, 16), (536256, 16), (665383, 18), (730176, 19), (747809, 19), (805426, 20), (1076531, 23),
    (1150000, 24), (1250000, 25), (1350000, 26), (1450000, 26), (1550000, 27), (1650000, 28),
    (1800000, 30), (1950000, 30), (2100000, 30), (2300000, 30), (2500000, 30), (2800000, 30),
    (3200000, 30), (4000000, 30),
]
ATTRIBUTE_POINTS = [
    (516647, 15), (569681, 15), (675639, 17), (761920, 17),
    (900000, 18), (1200000, 22), (1600000, 26), (2200000, 28),
]
SKILL_MAX_XP = 2_000_000        # shows level 30 on a PS5 (1.8M already does)
SKILL_BASE_LEVEL = 5            # a skill with no entry shows level 5 (polearms in save396)


def level_from(points, xp):
    """Highest level measured at or below xp (a lower bound; None below the first point)."""
    best = None
    for x, lvl in points:
        if x <= xp:
            best = lvl if best is None else max(best, lvl)
    return best


# ---- level <-> experience used by the editor
# Experience written for a target level. Skills: about 2050*L^2 up to 24, then the measured steps (1.35M showed 26,
# 1.55M 27, 1.65M 28, 1.8M 30); 29 is interpolated. Attributes: about 2300*L^2, 26 and 28 measured; 30 not measured
# yet, so the attribute curve is approximate above 22.
_SKILL_TOP = {26: 1_350_000, 27: 1_550_000, 28: 1_650_000, 29: 1_720_000, 30: 1_800_000}
_ATTR_TOP = {15: 510_000, 16: 590_000, 17: 670_000, 18: 800_000, 19: 950_000, 20: 1_030_000, 21: 1_110_000,
             22: 1_190_000, 23: 1_290_000, 24: 1_390_000, 25: 1_490_000, 26: 1_590_000, 27: 1_900_000,
             28: 2_200_000, 29: 2_900_000, 30: 3_500_000}
MAX_LEVEL = 30


def skill_xp(level):
    level = max(1, min(MAX_LEVEL, int(level)))
    if level <= SKILL_BASE_LEVEL:
        return 0
    if level < 11:      # measured: 26,176 showed 6, 142,056 showed 9, 218,816 showed 11
        return {6: 26_000, 7: 64_000, 8: 103_000, 9: 142_000, 10: 180_000}[level]
    if level in _SKILL_TOP and level >= 26:
        return _SKILL_TOP[level]
    return int(1421 * level ** 2.1)       # fits every measured point from 11 to 25


def attribute_xp(level):
    level = max(1, min(MAX_LEVEL, int(level)))
    return _ATTR_TOP.get(level, 2300 * level * level)


def _level(xp, table_fn):
    best = 0
    for lvl in range(1, MAX_LEVEL + 1):
        if table_fn(lvl) <= xp:
            best = lvl
    return best


def skill_level(xp):
    return _level(xp, skill_xp)


def attribute_level(xp):
    return _level(xp, attribute_xp)


def skill_xp_to_write(level):
    """Experience the editor writes for a skill level (30 gets a margin over the measured threshold)."""
    return SKILL_MAX_XP if int(level) >= MAX_LEVEL else skill_xp(level)


def attribute_xp_to_write(level):
    return attribute_xp(level)
