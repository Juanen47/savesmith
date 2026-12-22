"""What each potion and forged item takes, for kits with exactly the materials needed.

Facts gathered on 22 Dec 2026 from public guides, not from the game's files:
  A  https://kcd2db.com/potions/ and https://kcd2db.com/smithing/ (game 1.5.6): the figures used here
  B  https://www.powerpyx.com/kingdom-come-deliverance-2-all-potions-alchemy-recipes/ (base game potions)
     https://game-checklists.com/kcd2/blacksmithing-checklist/ (smithing)
Recipes where B gives something else, or that only A lists, are in UNSURE with the reason.
"""
# The base liquid is free at the alchemy bench. Names are the ones in the game's item table where it has the item.
# potion: (base, 'ingredient[*n], …'). One base per brew.
POTIONS = {
    'Aesop': ('Schnapps', "Belladonna, Boar's tusk, Comfrey*2"),
    'Anti-inflammatory potion': ('Water', 'Nettle, Valerian*2, Ginger'),
    'Aqua Vitalis': ('Water', 'Dandelion*2, Marigold'),
    'Artemisia': ('Schnapps', 'Wormwood*2, Sage'),
    'Bane poison': ('Wine', 'Wormwood, Belladonna*2, Amanita muscaria'),
    "Bowman's Brew": ('Schnapps', "Eyebright*2, St. John's wort"),
    "Buck's Blood": ('Oil', "St. John's wort, Dandelion, Comfrey"),
    'Chamomile brew': ('Wine', 'Chamomile*2, Sage'),
    'Cockerel': ('Schnapps', 'Valerian, Mint*2'),
    'Decoction of St. Roch': ('Wine', "St. John's wort*2, Ginger, Chamomile*2"),
    'Digestive Potion': ('Water', 'Nettle, Thistle*2, Charcoal'),
    'Dollmaker poison': ('Schnapps', 'Valerian, Herb Paris*2'),
    'Embrocation': ('Oil', "Eyebright, Poppy, Valerian, Boar's tusk"),
    'Essential oil': ('Oil', 'Chamomile*3, Sage, Valerian'),
    'Fever tonicum': ('Wine', 'Feverfew*3, Ginger*2, Elderberry leaves'),
    'Fox': ('Oil', "Nettle, St. John's wort, Belladonna, Charcoal"),
    "Hair o' the Dog": ('Water', "Sage, St. John's wort, Mint"),
    'Lead shot gunpowder': ('Water', 'Sulphur, Saltpetre, Charcoal'),
    'Lethean Water': ('Schnapps', 'Wormwood*2, Belladonna, Henbane'),
    'Lion perfume': ('Schnapps', 'Sage*2, Mint*2'),
    'Lullaby potion': ('Oil', 'Poppy, Herb Paris, Thistle'),
    'Mandrake Decoction': ('Wine', 'Mandrake root, Sage*2, Freshwater pearl'),
    'Marigold decoction': ('Water', 'Nettle, Marigold*2'),
    'Mintha perfume': ('Wine', 'Dandelion*3, Marigold, Mint'),
    'Moonshine': ('Schnapps', 'Mint*2, Wormwood*2'),
    'Nighthawk': ('Water', 'Eyebright*2, Belladonna, Chamomile'),
    'Painkiller brew': ('Schnapps', 'Poppy*3, Comfrey, Marigold'),
    'Quickfinger potion': ('Water', 'Eyebright*2, Valerian*2, Cobweb'),
    'Saviour Schnapps': ('Wine', 'Nettle, Belladonna*2'),
    'Scattershot powder': ('Water', 'Sulphur, Saltpetre, Leached coal'),
    'Soap': ('Oil', 'Thistle*2, Dandelion, Charcoal'),
}
SMITHING = {
    'Bearded axe': 'Scrap metal, Steel',
    'Broad axe': 'Iron*2, Steel, Fastening material',
    "Horseman's pick": 'Iron*2, Frankfurt steel, Fastening material',
    "Knight's axe": 'Iron*2, Toledo steel*2, Copper, Fastening material',
    'Calvaria axe': 'Coloured gold*2, Tincal, Dogfish skin*2, Exotic wood, Toledo steel, Sheet steel',
    'Cuman fokos': 'Fastening material, Iron, Frankfurt steel',
    "Executioner's axe": 'Iron*2, Toledo steel',
    'Work axe': 'Scrap metal*2',
    "Carpenter's axe": 'Scrap metal, Iron',
    'Dragon fang axe': 'Toledo steel*2, Deer skin, Fastening material*2, Iron*2, Exotic wood*2, Dragon claw',
    "Brunswick's poleaxe": 'Fastening material, Iron*3, Frankfurt steel',
    'Broad longsword': 'Cow skin, Pear sword pommel, Ordinary sword guard, Frankfurt steel*3, Iron*2',
    'Common longsword': 'Iron*2, Coin sword pommel, Ordinary sword guard, Pig skin, Steel*3',
    'Duelling longsword': 'Deer skin, Horned sword guard, Pear sword pommel, Toledo steel*3, Iron*2',
    "Henry's sword reforged": "Henry's longsword, Toledo steel*3",
    'Lingua belli longsword': 'Acidum chloridum, Tincal*2, Coloured gold, Horned sword guard, Eight-sided sword pommel, Toledo steel*2, Sheet steel',
    "Knight's longsword": 'Pig skin, Coin sword pommel, Straight sword guard, Steel*3, Scrap metal*2',
    "Reforged Radzig Kobyla's sword": "Radzig Kobyla's longsword, Toledo steel*3",
    'Battle longsword': 'Cow skin, Eight-sided sword pommel, Horned sword guard, Frankfurt steel*3, Iron*3',
    "Farmer's horseshoes": 'Scrap metal',
    "Knight's horseshoes": 'Scrap metal*2',
    "Nobleman's horseshoes": 'Iron',
    'Lovarian horseshoes': 'Iron*2',
    'Racing horseshoes': 'Iron*2, Frankfurt steel',
    'Ghostly horseshoes': 'Iron*2, Toledo steel',
    'Spiked horseshoes': 'Scrap metal',
    'Hunting sword': 'Steel*2, Scrap metal, Fastening material',
    'Falchion': 'Iron, Frankfurt steel*3, Coin sword pommel',
    'Shell hunting sword': 'Toledo steel*2, Fastening material, Antler shards*2, Iron',
    'Cuman shashka': 'Iron, Frankfurt steel*2, Fastening material, Copper',
    "Noble's hunting sword": 'Copper, Toledo steel*2, Iron*2, Fastening material, Exotic wood',
    "Blacksmith's defender": 'Ordinary sword guard, Pig skin, Coin sword pommel, Steel*2, Scrap metal*2',
    'Common sabre': 'Fastening material, Scrap metal, Frankfurt steel*2',
    "Lion's roar Kilij": 'Coloured gold*2, Enamel powder, Jasper*2, Acidum chloridum, Exotic wood, Dogfish skin*2, Toledo steel*2',
    "Ataman's sabre": 'Iron, Toledo steel*2, Deer skin, Copper*2, Fastening material',
    'Basilard': 'Fastening material, Copper, Exotic wood, Toledo steel, Iron',
    'Broadsword': 'Straight sword guard, Copper, Cow skin, Coin sword pommel, Frankfurt steel, Iron',
    "Noble's sword": 'Deer skin, Decorated sword pommel, Horned sword guard, Toledo steel, Iron',
    'Homemade hunting sword': 'Scrap metal*2, Fastening material',
    'Military sword': 'Ordinary sword guard, Pig skin, Coin sword pommel, Steel, Iron',
    "Knight's sword": 'Coin sword pommel, Reinforced sword guard, Frankfurt steel*2, Scrap metal*2, Cow skin',
    "St. George's sword": 'Coloured gold*2, Rock pitch, Enamel powder*2, Exotic wood, Straight sword guard, Decorated sword pommel, Toledo steel*2',
}
UNSURE = {
    'Anti-inflammatory potion': 'one source', 'Decoction of St. Roch': 'one source', 'Essential oil': 'one source',
    'Lead shot gunpowder': 'one source', 'Scattershot powder': 'one source',
    "Reforged Radzig Kobyla's sword": 'one source', "Blacksmith's defender": 'one source',
    'Broad axe': 'the other source says 1 iron and 2 fastening material',
    'Common longsword': 'the other source leaves out the pig skin',
    'Common sabre': 'the other source says “scrap steel”',
    'Military sword': 'the other source says 4 guards',
}


def parse(text):
    out = []
    for part in text.split(', '):
        n, _, q = part.partition('*')
        out.append((n, int(q or 1)))
    return out


QUALITY = (('weak', 'weak '), ('normal', ''), ('strong', 'strong '), ('henry', "henry's "))
NOT_POTIONS = ('Lead shot gunpowder', 'Scattershot powder')


def resolve(catalog):
    """{'recipes': [{id, kind, name, base, items: [{cls, name, q, single}], unsure}], 'potions': [{name, variants}]}
    for the names found in catalog ({guid: name}). A recipe with a material the table lacks (DLC) is left out."""
    first = {}
    for g, n in catalog.items():
        first.setdefault(n.lower(), (g, n))
    recipes = []
    rows = [('alchemy', n, b, t) for n, (b, t) in POTIONS.items()] + [('smithing', n, None, t) for n, t in SMITHING.items()]
    for kind, name, base, text in rows:
        parts = parse(text)
        if any(m.lower() not in first for m, _ in parts):
            continue
        items = []
        for m, q in parts:
            g, n = first[m.lower()]
            items.append({'cls': g, 'name': n, 'q': q, 'single': n.endswith('longsword')})
        recipes.append({'id': kind + ':' + name, 'kind': kind, 'name': first.get(name.lower(), ('', name))[1], 'base': base,
                        'items': items, 'unsure': UNSURE.get(name)})
    potions = []
    for name in POTIONS:
        if name in NOT_POTIONS:
            continue
        var = {}
        for q, pre in QUALITY:
            hit = first.get(pre + name.lower()) or first.get(pre + name.lower() + ' effect')
            if hit:
                var[q] = {'cls': hit[0], 'name': hit[1]}
        if 'normal' in var:
            potions.append({'name': var['normal']['name'], 'variants': var})
    return {'recipes': recipes, 'potions': potions}
