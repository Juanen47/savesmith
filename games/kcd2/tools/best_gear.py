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

# Material kits: the game's tables say what each recipe needs and the save can't change that, so the closest thing to
# free crafting is a stock of the usual ingredients. Fresh herbs (the game dries them itself), alchemy bases and the
# gunpowder parts of the shot recipes; the smith's metals and parts.
ALCHEMY_KIT = (
    'Amanita muscaria', 'Belladonna', 'Chamomile', 'Comfrey', 'Dandelion', 'Elderberry leaves', 'Eyebright', 'Feverfew',
    'Henbane', 'Herb Paris', 'Marigold', 'Mint', 'Nettle', 'Poppy', 'Sage', "St. John's wort", 'Thistle', 'Valerian',
    'Wormwood', 'Artemisia', 'Cave mushroom', 'Cobweb', 'Ginger', 'Frankincense',
    'Wine', 'Schnapps', 'Lard', 'Charcoal', 'Sulphur', 'Saltpetre',
)
SMITH_KIT = ('Iron', 'Steel', 'Frankfurt steel', 'Toledo steel', 'Copper', 'Silver nuggets', 'Horn', 'Deer antlers',
             'Exotic wood', 'Charcoal')

# Alchemy recipe papers, found by name ('Recipe for …', '… recipe'); the miller's is a cooking recipe for a quest.
NOT_PAPERS = ("miller's recipe",)


def resolve(catalog):
    """{'gear': [{cls, name}], 'ammo': [{cls, name}]} for the names found in catalog ({guid: name})."""
    first = {}
    for g, n in catalog.items():
        first.setdefault(n.lower(), (g, n))
    pick = lambda names: [{'cls': first[n.lower()][0], 'name': first[n.lower()][1]} for n in names if n.lower() in first]
    papers = sorted({n for n in first if 'recipe' in n and n not in NOT_PAPERS})
    return {'gear': pick(GEAR), 'ammo': pick(AMMO), 'alchemyKit': pick(ALCHEMY_KIT), 'smithKit': pick(SMITH_KIT),
            'recipePapers': [{'cls': first[n][0], 'name': first[n][1]} for n in papers]}
