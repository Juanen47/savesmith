"""Approximate item categories, worked out from the item's English name (and description as a fallback).

The game keeps each item's real category in its own tables (Tables/Libs/Tables/Item in the PC version), which a PS5
save doesn't include. These rules mirror the inventory's groups closely enough to browse by; anything they can't
place goes to 'misc'. The first matching rule wins, so the specific ones come first.
"""
import re

CATEGORIES = (
    ('weapons', 'Weapons'), ('ammo', 'Ammunition'), ('shields', 'Shields'), ('armour', 'Armour'),
    ('clothing', 'Clothing'), ('jewellery', 'Jewellery'), ('horse', 'Horse gear'), ('food', 'Food and drink'),
    ('herbs', 'Herbs'), ('alchemy', 'Potions and alchemy'), ('documents', 'Documents'), ('keys', 'Keys'),
    ('materials', 'Crafting materials'), ('tools', 'Tools and kits'), ('misc', 'Miscellaneous'),
)

def _w(words):
    return re.compile(r'\b(?:%s)\b' % '|'.join(words), re.I)

# (category, pattern on the name); checked in order
NAME_RULES = [
    ('keys', _w(['keys?', 'key to', 'keys to'])),
    ('documents', _w(['map', 'letter', 'book', 'manuscript', 'recipe', 'scroll', 'note', 'notes', 'deed', 'charter',
                      'bible', 'psalter', 'studies', 'treatise', 'chronicle', 'codex', 'diary', 'journal', 'order',
                      'list', 'message', 'pass', 'permit', 'contract', 'on the [a-z ]+', 'prayer', 'instructions',
                      'missive', 'decree', 'warrant', 'ledger', 'page', 'pages', 'poem', 'song', 'sketch',
                      'training', 'teachings', 'ius', 'remedies for', 'lessons?', 'tales?', 'legend'])),
    ('documents', re.compile(r'^on ', re.I)),
    ('tools', _w(['die', 'dice'])),
    ('horse', _w(['saddle', 'saddles', 'bridle', 'briddle', 'harness', 'caparison', 'chanfron', 'horseshoes?',
                  'stirrups?', 'crupper', 'peytral', 'barding', 'saddlebags?'])),
    ('materials', _w(['tusk', 'hide', 'pelt', 'skin', 'feathers?', 'bones?', 'skull', 'tooth', 'teeth', 'horn',
                      'claws?', 'antlers?', 'scraps'])),
    ('ammo', _w(['arrows?', 'bolts?', 'quiver', 'shot', 'ball', 'gunpowder', 'black powder'])),
    ('shields', _w(['shield', 'pavese', 'buckler', 'targe', 'heater'])),
    ('armour', _w(['coat of plates', 'padded collar', 'mail hood', 'mail coif'])),
    ('clothing', _w(['chaperon', 'hood', 'hat', 'cap', 'surcoat', 'waffenrock', 'tunic', 'coat', 'cotehardie',
                     'pourpoint', 'caftan', 'dress'])),
    ('weapons', _w(['sword', 'longsword', 'shortsword', 'sabre', 'saber', 'falchion', 'messer', 'axe', 'mace',
                    'hammer', 'flail', 'morningstar', 'club', 'cudgel', 'polearm', 'halberd', 'glaive', 'bardiche',
                    'spear', 'lance', 'pike', 'partisan', 'guisarme', 'bow', 'longbow', 'crossbow', 'arbalest',
                    'handgonne', 'gun', 'pistol', 'firelance', 'dagger', 'knife', 'stiletto', 'baselard', 'basilard',
                    'rondel', 'hunting sword', 'cleaver', 'pick', 'warhammer', 'pollaxe', 'poleaxe', 'staff',
                    'executioner'])),
    ('armour', _w(['helmet', 'bascinet', 'sallet', 'kettle hat', 'barbute', 'armet', 'skullcap', 'cuirass',
                   'brigandine', 'breastplate', 'plate', 'plating', 'mail', 'hauberk', 'haubergeon', 'coif', 'aventail',
                   'gauntlets', 'vambraces?', 'rerebraces?', 'couters', 'cuisses', 'greaves', 'sabatons', 'poleyns',
                   'falds', 'kastenbrust', 'pauldrons?', 'spaulders?', 'gorget', 'bevor', 'rondels', 'gambeson',
                   'aketon', 'jack', 'arming', 'legs', 'arms', 'hands', 'visor', 'lamellar', 'scale', 'cervelliere',
                   'kettle', 'chapel de fer', 'great helm', 'headpiece', 'crest', 'coat of plates'])),
    ('jewellery', _w(['ring', 'necklace', 'brooch', 'badge', 'amulet', 'pendant', 'rosary', 'chain',
                      'bracelet', 'medallion', 'circlet', 'diadem', 'locket', 'earrings?', 'cross'])),
    ('clothing', _w(['hood', 'hat', 'cap', 'hose', 'dress', 'coat', 'tunic', 'shoes', 'boots', 'waffenrock',
                     'caftan', 'cotehardie', 'pourpoint', 'gloves', 'apron', 'surcoat', 'chaperon', 'shirt',
                     'headscarf', 'scarf', 'sleeves', 'habit', 'robe', 'veil', 'bonnet', 'headband', 'wreath',
                     'mitts', 'cloak', 'mantle', 'doublet', 'jerkin', 'gown', 'trousers', 'breeches', 'belt',
                     'spurs', 'quilted', 'kirtle', 'houppelande', 'jacket', 'vest', 'chemise', 'loincloth',
                     'stockings', 'socks', 'cowl', 'mask', 'turban', 'chaplet', 'feathers', 'skirt', 'bag', 'purse',
                     'pouch', 'satchel'])),
    ('alchemy', _w(['potion', 'schnapps', 'tonic', 'tonicum', 'decoction', 'elixir', 'poison', 'salve', 'balm',
                    'brew', 'remedy', 'tincture', 'draught', 'philtre', 'aqua', 'perfume', 'soap', 'syrup', 'oil',
                    'bane', 'cure', 'medicine', 'schnaps'])),
    ('food', _w(['kolach', 'wine', 'beer', 'mead', 'salami', 'moonshine'])),
    ('herbs', _w(['herbs?', 'chamomile', 'marigold', 'nettle', 'sage', 'mint', 'thistle', 'belladonna', 'poppy',
                  'wormwood', 'comfrey', 'valerian', 'dandelion', 'eyebright', 'mugwort', 'hogweed', 'henbane',
                  'st\\. john', 'sage', 'lavender', 'thyme', 'plantain', 'yarrow', 'rose', 'mushrooms?', 'amanita',
                  'fly agaric', 'cobweb', 'charcoal', 'bryony', 'feverfew', 'artemisia', 'herb paris'])),
    ('food', _w(['meat', 'tenderloin', 'rump', 'kidneys', 'heart', 'liver', 'bread', 'cheese', 'apple', 'pear',
                 'plum', 'cabbage', 'carrot', 'onion', 'garlic', 'turnip', 'beet', 'pea', 'peas', 'beans', 'porridge',
                 'stew', 'soup', 'goulash', 'sausage', 'bacon', 'ham', 'fish', 'carp', 'perch', 'pike', 'trout',
                 'eel', 'chicken', 'pork', 'beef', 'mutton', 'venison', 'boar', 'hare', 'rabbit', 'pheasant',
                 'egg', 'eggs', 'honey', 'wine', 'beer', 'mead', 'ale', 'moonshine', 'water', 'milk', 'cake', 'pie',
                 'pastry', 'cherries', 'cherry', 'berries', 'strawberries', 'blueberries', 'nuts', 'hazelnuts',
                 'walnuts', 'lard', 'gingerbread', 'stuffed', 'roast', 'roasted', 'dried', 'smoked', 'cooked',
                 'raw', 'potage', 'kolach', 'flour', 'gruel', 'dumplings', 'brisket', 'loin', 'ribs', 'drumstick', 'wing', 'tongue'])),
    ('tools', _w(['kit', 'lockpicks?', 'whetstone', 'tools?', 'repair', 'pickaxe', 'shovel', 'fishing rod', 'lute',
                  'flute', 'die', 'dice', 'bandage', 'torch', 'lantern', 'mortar'])),
    ('materials', _w(['ingot', 'iron', 'steel', 'scrap', 'metal', 'linen', 'cloth', 'leather', 'pelt', 'hide',
                      'skin', 'wood', 'timber', 'coal', 'ore', 'silver', 'gold', 'copper', 'tin', 'wax', 'feather',
                      'string', 'thread', 'wool', 'pommel', 'guard', 'blade', 'hilt', 'grip', 'fuller', 'bone',
                      'skull', 'tooth', 'teeth', 'horn', 'claw', 'antler', 'tusk', 'fat', 'sulphur', 'saltpetre',
                      'nitre', 'salt', 'canvas'])),
]

DESC_RULES = [
    ('food', _w(['eat', 'edible', 'nourishment', 'tasty', 'delicious', 'cook', 'cooked', 'drink', 'meal'])),
    ('alchemy', _w(['potion', 'alchemy', 'alchemist', 'effect lasts'])),
    ('herbs', _w(['herb', 'plant', 'flower', 'grows'])),
    ('documents', _w(['read', 'written', 'page', 'author', 'parchment'])),
    ('weapons', _w(['weapon', 'blade', 'strike', 'swing', 'shoot'])),
    ('clothing', _w(['worn', 'wear', 'garment', 'clothing', 'linen tunic'])),
    ('materials', _w(['material', 'craft', 'forge', 'smith', 'tailor', 'canvas'])),
]


def category(name, description=''):
    """Category key for an item, from its English name and description."""
    for key, rx in NAME_RULES:
        if rx.search(name or ''):
            return key
    for key, rx in DESC_RULES:
        if rx.search(description or ''):
            return key
    return 'misc'
