"""Trophies Savesmith can leave one step away. The PS5 doesn't let a save award a trophy: the game awards it when its
condition is met. Counters live in the save's statistics table (kcd2.get_stats); Savesmith sets them at the goal, so the
trophy pops on load if the game checks then, or after doing the action once more if it checks when the counter moves. Other trophies need items the player may not have. Story trophies can't be
prepared from the save.

Trophy conditions after PowerPyx's KCD2 trophy guide; stat names from the save.

PS5 test, 21 Dec 2026 (firmware 14.42): the game checks counters when it loads a save. Popped on load: Under Pressure,
Weapon of Choice, Nimble Fingers, Reforged, High Noon, Overkill (ON_LOAD). Fancy Fighting and Without Protection didn't
pop because the tester already had them, so they are unproven either way. Original Gunslinger and Shiny need the
action in the game.

Groschen Must Flow: MoneySpentInShops counts tenths of a groschen (across the tester's saves the purse drops by the same
number the counter gains), so the goal is 100,000. At about 10,000 nothing happened; at 100,000 it popped on load
(22 Dec 2026). In that same save the tester reported no pop for Been There, Done That (QuestsCompleted at 200) or Lights
Out (both stealth kill counters), so they are out.

Bohemian Sniper popped on load. Jack of All Trades did not: it needs seven minigames and the archery contest has no
counter. Trophies are awarded by the game's scripts, not stored in the save.
"""

# Counters are set right at the goal: if the game checks trophies when it loads a save, they pop at once; if it checks
# when the counter moves, doing the action once more takes it past the goal.
WEAPON_STATS = ('HumansKilledWithDagger', 'HumansKilledWithFlail', 'HumansKilledWithMace', 'HumansKilledWithSabre',
                'HumansKilledWithSword', 'HumansKilledWithLongSword', 'HumansKilledWithHuntingSword',
                'HumansKilledWithAxe', 'HumansKilledWithHalberd', 'HumansKilledWithBow', 'HumansKilledWithUnarmed',
                'HumansKilledWithCrossbowLight', 'HumansKilledWithCrossbowMedium', 'HumansKilledWithCrossbowHeavy',
                'HumansKilledWithRifle')

# id: (name, what to do in the game if it doesn't pop on load, {stat: value it is raised to (never lowered)},
#      [(item name, amount or None)])
TROPHIES = {
    'under_pressure': ('Under Pressure', 'Win a fight while bleeding.', {'SkirmishesWonWhileBleeding': 3}, []),
    # MoneySpentInShops counts tenths of a groschen, like the purse: 100,000 is 10,000 groschen
    'groschen_must_flow': ('Groschen Must Flow', 'Buy anything from a trader.', {'MoneySpentInShops': 100000}, []),
    'weapon_of_choice': ('Weapon of Choice', 'Kill an enemy (any weapon).', {k: 1 for k in WEAPON_STATS}, []),
    'fancy_fighting': ('Fancy Fighting', 'Kill an enemy with a combo.', {'EnemiesKilledWithCombo': 1}, []),
    'without_protection': ('Without Protection', 'Break an enemy’s shield.', {'EnemyShieldsDestroyed': 1}, []),
    'nimble_fingers': ('Nimble Fingers', 'Pick a very hard lock.', {'VeryHardLocksPicked': 1}, []),
    'gunslinger': ('Original Gunslinger, High Noon, Overkill',
                   'Carry the four firearms loaded at once; shoot a gunman and a hare with one.',
                   {'RifleEnemiesKilledWithRifle': 1, 'HaresKilledWithRifle': 1},
                   [('Pistole', None), ("Master's handgonne", None), ('Hook gun', None), ("Marksman's hook gun", None),
                    ('Battle shot', 40)]),
    'bohemian_sniper': ('Bohemian Sniper', 'Kill a bandit with a crossbow headshot from 30 m or more.',
                        {'MaximumDistanceOfCrossbowHeadshot': 60.0, 'EnemiesKilledWithHeadshot': 1,
                         'HumansKilledWithHeadshot': 1}, []),
    'jack_of_all_trades': ('Jack of All Trades',
                           'Do the seven minigames once: dice, alchemy, smithing, sharpening, pickpocketing, lockpicking and an archery contest.',
                           {k: 1 for k in ('PotionsBrewed', 'BlacksmithingCraftedItems', 'LocksPicked', 'VeryEasyLocksPicked',
                                           'ItemsPickpocketed', 'PickpocketingStarted', 'DiceGamesWon',
                                           'GrindstoneUsed', 'WeaponsSharpened', 'ItemsRepaired')}, []),
    # Goes the other way: the counters must read 0 when the story ends.
    'lent': ('Lent', 'Finish the story without eating meat or killing animals from here on.',
             {'MeatsConsumed': 0, 'AnimalsKilled': 0, 'HaresKilled': 0, 'SheepKilled': 0}, []),
    'hic_hic_boom': ('Hic-Hic-Boom', 'Very drunk, brew the lead shot gunpowder at an alchemy bench and get it wrong.', {},
                     [('Recipe for lead shot gunpowder', None), ('Sulphur', 5), ('Saltpetre', 5), ('Charcoal', 5),
                      ('Moonshine', 10)]),
    'shiny': ('Shiny', 'Win a game of dice using the Emperor’s badge.', {}, [("Gold Emperor's badge", None)]),
    'reforged': ('Reforged', 'Upgrade Radzig Kobyla’s longsword at an anvil (the recipe comes with Blacksmithing).',
                 {'RaczekSwordReforged': 1}, [("Radzig Kobyla's longsword", None)]),
}


ON_LOAD = {'groschen_must_flow', 'under_pressure', 'weapon_of_choice', 'nimble_fingers', 'reforged', 'gunslinger', 'bohemian_sniper'}
# Set to exactly this value, even if it lowers the counter.
EXACT = {'lent'}


def resolve(catalog):
    """[{id, name, todo, stats, items: [{cls, name, amount}]}] with the item names found in catalog ({guid: name})."""
    first = {}
    for g, n in catalog.items():
        first.setdefault(n.lower(), (g, n))
    out = []
    for tid, (name, todo, stats, items) in TROPHIES.items():
        its = [{'cls': first[n.lower()][0], 'name': first[n.lower()][1], 'amount': a} for n, a in items if n.lower() in first]
        if items and not its:
            continue
        out.append({'id': tid, 'name': name, 'todo': todo, 'stats': stats, 'items': its, 'onLoad': tid in ON_LOAD, 'exact': tid in EXACT})
    return out


def stats_for(ids, current):
    """{stat: value} to write for the trophies `ids`, raising only (current: kcd2.get_stats)."""
    out = {}
    for tid in ids:
        if tid not in TROPHIES:
            raise ValueError('unknown trophy %r' % tid)
        for k, v in TROPHIES[tid][2].items():
            if k in current and (tid in EXACT and current[k] != v or current[k] < v):
                out[k] = v if tid in EXACT else max(out.get(k, 0), v)
    return out
