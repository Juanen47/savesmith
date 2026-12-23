"""Read a decrypted Lords of the Fallen zip and write edited copies of it."""
import datetime as dt
import json
import os
import re
import zipfile

from lotf_ps5 import GAME
import lotf_save as S

FILE = 'ue4savegame.dpx.sav'
# {asset id: [name, category, highest level]}, from LOTFCalc (MIT, see NOTICE)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'items.json'), encoding='utf-8') as _f:
    ITEMS = json.load(_f)


def copies(path):
    """{slot: {image: data}}: each character's rotating copies, e.g. {'00': {'sdimg_Save00': …, 'sdimg_Save00b1': …}}."""
    out = {}
    with zipfile.ZipFile(path) as z:
        for image in GAME.images_in({n.split('/', 1)[0] for n in z.namelist()}):
            out.setdefault(re.match(r'sdimg_Save(\d\d)', image)[1], {})[image] = z.read('%s/%s' % (image, FILE))
    return out


def newest(images):
    """The copy the game saved last, as (image, Character)."""
    return max(((i, S.character(b)) for i, b in images.items()), key=lambda x: x[1].date)


def with_gear(b, assets, upgraded):
    """A copy of the save with one of each weapon or armour piece it doesn't hold yet, the weapons at their highest level."""
    held = {i[0] for i in S.inventory(b)}
    return S.with_items(b, [(a, 1, ITEMS[a][2] if upgraded else 0) for a in assets if a not in held])


# The build with the highest attack rating with every attribute at 99, worked out with LOTFCalc's data (game version 2.5)
# for two weapons at +10, and the armour with the highest total defence: {slot: asset}. The rings and the pendant are
# chosen by what the game says they do. Runes aren't set: how the save keeps them hasn't been seen.
BUILD = {0: 'WPN_PLA_GH_NecromancerGreatHammer', 3: 'WPN_PLA_GH_FatherOfMiseryGreatHammer',
         13: 'ARM_Armor_Head_Penitent', 14: 'ARM_Armor_Chest_HeavyUmbral', 15: 'ARM_Armor_Arms_HeavyUmbral',
         16: 'ARM_Armor_Legs_HeavyUmbral', 22: 'ARM_Accessories_Ring_Ring13', 23: 'ARM_Accessories_Ring_Ring44',
         24: 'ARM_Accessories_Amulet_Amulet24'}
FRAGMENT, MAX_FRAGMENTS = 'ITM_UPG_HealthPotionUpgrade', 20     # Saintly Quintessence, what the Sanguinarix is upgraded with


def with_build(b):
    """A copy of the save wearing BUILD, with every attribute at 99."""
    held = {i[0] for i in S.inventory(b)}
    b = S.with_items(b, [(a, 1, ITEMS[a][2] if a in ITEMS else 0) for a in BUILD.values() if a not in held])
    return S.with_equipped(S.with_attributes(b, dict.fromkeys(S.ATTRIBUTES, S.MAX_ATTRIBUTE)), BUILD)


def with_fragments(b, n):
    """A copy of the save holding `n` fragments to upgrade the Sanguinarix."""
    if not 1 <= n <= MAX_FRAGMENTS:
        raise ValueError('fragments must be 1-%d' % MAX_FRAGMENTS)
    if any(i[0] == FRAGMENT for i in S.inventory(b)):
        return S.with_amounts(b, {FRAGMENT: n})
    return S.with_items(b, [(FRAGMENT, n, 0)])


def write_copy(src, slot, change):
    """A new zip next to `src` with the images of one character, change(data) applied to each. Returns its path."""
    images = copies(src).get(slot)
    if not images:
        raise ValueError('no character in slot %s' % slot)
    edited = {i: change(b) for i, b in images.items()}
    out = os.path.join(os.path.dirname(os.path.abspath(src)),
                       'edited-save%s-%s_dec.zip' % (slot, dt.datetime.now().strftime('%Y%m%d-%H%M%S')))
    try:
        with zipfile.ZipFile(src) as z, zipfile.ZipFile(out + '.part', 'w', zipfile.ZIP_STORED) as w:
            for n in z.namelist():
                image, rel = n.split('/', 1)
                if image in edited:
                    w.writestr(n, edited[image] if rel == FILE else z.read(n))
        os.replace(out + '.part', out)
    finally:
        if os.path.exists(out + '.part'):
            os.remove(out + '.part')
    return out
