"""The 'best gear' preset: names as in the game's item table, resolved to IDs from the local catalog.

Armour after GamesRadar's KCD2 best-armour guide (pieces from several sets, all sold in Kuttenberg); weapons
after the strongest-weapons lists (Duelling longsword rather than Radzig's reforged sword, a quest item).
The save holds no item stats, so this is a choice by name, checked with the user on 21 Dec 2026.
Several IDs share a name (they look like colour variants: same description); the first one in the table is used.
"""
GEAR = (
    'Brocade hood', "Noble's bascinet", 'Mail hood with a coat of arms', 'Aketon short', 'Hauberk long',
    'Riding waffenrock', 'Milanese cuirass', 'Nuremberg gauntlets', 'Nuremberg plate gauntlets', "Noble's plate legs",
    'Duelling longsword', "Ranyek's bow", 'Reinforced heavy crossbow',
)
AMMO = ('Battle arrow', 'Better piercing arrow', 'Piercing arrow', 'Enhanced long-range arrow',
        'Battle bolt', 'Enhanced piercing bolt', 'Piercing bolt', 'Sharpshooter\'s bolt')


def resolve(catalog):
    """{'gear': [{cls, name}], 'ammo': [{cls, name}]} for the names found in catalog ({guid: name})."""
    first = {}
    for g, n in catalog.items():
        first.setdefault(n.lower(), (g, n))
    pick = lambda names: [{'cls': first[n.lower()][0], 'name': first[n.lower()][1]} for n in names if n.lower() in first]
    return {'gear': pick(GEAR), 'ammo': pick(AMMO)}
