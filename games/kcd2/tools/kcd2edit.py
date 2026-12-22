"""kcd2edit: command-line editor for decrypted KCD2 PS5 saves (the zip GarlicTransfer/GarlicSaves gives).

    python -I tools/kcd2edit.py list   IN.zip
    python -I tools/kcd2edit.py info   IN.zip --save save396
    python -I tools/kcd2edit.py items  IN.zip --save save396 [--find texto]
    python -I tools/kcd2edit.py catalog [--find texto]
    python -I tools/kcd2edit.py edit   IN.zip OUT.zip --save save396 [cambios...]

Changes for `edit`:
    --groschen 5000          money, in groschen (one decimal allowed)
    --max-skills             the 15 skills the game shows to level 30 (tested on a PS5)
    --skill swords=2000000   one skill's experience (repeatable)
    --max-attributes         every attribute to the provisional max experience (EXPERIMENTAL: cap not measured yet)
    --attribute strength=..  one attribute's experience (repeatable)
    --add-item NAME_OR_GUID[:AMOUNT]   add an item (repeatable, EXPERIMENTAL: not tested on a PS5 yet)
    --perk-points SKILL=N               unspent perk points of a skill (repeatable)

The edited save is written to both sdimg_playline0 and sdimg_sce_bu_playline0; everything else in the zip is copied
byte for byte, in the original order, uncompressed (as the decrypted zip is). The input zip is never modified.
"""
import argparse
import csv
import re
import io
import json
import os
import sys
import tempfile
import uuid
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kcd2  # noqa: E402
import levels  # noqa: E402
from kcd2 import KCD2Save  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# Item and perk names: local tables with columns id,name(,description), never redistributed with Savesmith.
# kcd2-cheat (https://github.com/pryans/kcd2-cheat) has them but no license, so Savesmith downloads them from there to
# the user's own computer (download_tables) into ~/Documents/Savesmith/tables/kcd2. data/ and a local clone in refs/
# are also looked at, for development.
TABLES_COMMIT = '2ce4ff0dec4ee01a0a68b12c1397c957957ec37a'      # the kcd2-cheat version Savesmith was tested with
TABLES_URL = 'https://raw.githubusercontent.com/pryans/kcd2-cheat/%s/docs/%%s' % TABLES_COMMIT
_DOCS = os.path.join(os.path.expanduser('~'), 'Documents')
_DATA = os.environ.get('SAVESMITH_DATA') or next(
    (d for d in (os.path.join(_DOCS, 'Savesmith'), os.path.join(_DOCS, 'Forja')) if os.path.isdir(d)),  # Forja: up to 0.1.0
    os.path.join(_DOCS, 'Savesmith'))
TABLES_DIR = os.path.join(_DATA, 'tables', 'kcd2')
TABLE_FILES = ('items.csv', 'perks.csv')


def _table(name):
    places = (os.path.join(TABLES_DIR, name), os.path.join(HERE, '..', 'data', name),
              os.path.join(HERE, '..', '..', '..', 'refs', 'kcd2-cheat', 'docs', name))
    return next((p for p in places if os.path.exists(p)), places[0])


def tables_available():
    return all(os.path.exists(_table(n)) for n in TABLE_FILES)


def download_tables():
    """Fetch items.csv and perks.csv from kcd2-cheat (pinned commit) into TABLES_DIR. Each file is checked (header,
    size, rows) and replaced only once complete. Returns {file: rows}."""
    import urllib.request
    os.makedirs(TABLES_DIR, exist_ok=True)
    out = {}
    for name in TABLE_FILES:
        req = urllib.request.Request(TABLES_URL % name, headers={'User-Agent': 'Savesmith'})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(20 * 1024 * 1024 + 1)
        if len(data) > 20 * 1024 * 1024:
            raise ValueError('%s is too large' % name)
        text = data.decode('utf-8')
        rows = list(csv.DictReader(text.splitlines()))
        if not rows or not {'id', 'name'} <= set(rows[0]) or not all(re.fullmatch(r'[0-9a-fA-F-]{36}|\d+', r['id'] or '') for r in rows):
            raise ValueError('%s does not look like a kcd2-cheat table' % name)
        tmp = os.path.join(TABLES_DIR, name + '.part')
        with open(tmp, 'wb') as f:
            f.write(data)
        os.replace(tmp, os.path.join(TABLES_DIR, name))
        out[name] = len(rows)
    return out


RECIPE_PREFIX = {'blacksmithing': 'BS recipe - ', 'alchemy': 'Alch recipe - '}


def load_recipes():
    """{'blacksmithing': [(guid, name)], 'alchemy': [...]} from the local perk table; empty lists without one."""
    out = {k: [] for k in RECIPE_PREFIX}
    path = _table('perks.csv')
    if not os.path.exists(path):
        return out
    with open(path, encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            for kind, pre in RECIPE_PREFIX.items():
                if row.get('name', '').startswith(pre):
                    out[kind].append((uuid.UUID(row['id']), row['name'][len(pre):]))
    return out
# Recipes grouped to find which ones crash the game (all 84 at once did; one base-game recipe alone loaded).
RECIPE_QUEST = ('kovani', 'reforged', 'poustevnik', 'bruncvik')
RECIPE_ODD = ('r_kovartrainingsword', 'respec', 'mrchcurespiritus', 'mrchcurewater', 'fakeblood')


def recipe_group(kind, name):
    """'quest', 'odd' or the kind ('blacksmithing', 'alchemy') for a recipe of load_recipes()."""
    n = name.lower()
    if n in RECIPE_ODD:
        return 'odd'
    if any(k in n for k in RECIPE_QUEST):
        return 'quest'
    return kind


# Tested on a PS5 (21 Dec 2026): every blacksmithing recipe, the quest ones too, loads and shows in the game. Alchemy
# recipes written to the save load but the game doesn't show them, and one of sneak, hair o' dog, dementia, vitality
# crashes it: alchemy goes in as the recipe papers, which the player reads in the game.
SAFE_RECIPE_GROUPS = {'blacksmithing': ('blacksmithing', 'quest')}


def safe_recipes(kind):
    """[(guid, name)] of the recipes of `kind` Savesmith writes to the save (SAFE_RECIPE_GROUPS)."""
    groups = recipe_groups()
    return [(g, n) for grp in SAFE_RECIPE_GROUPS.get(kind, ()) for _, g, n in groups.get(grp, [])]


# Codex entries: unlock records of category 46ce11b0… in every save seen ('Camping', 'Locks', 'Suchdol'…). In the perk
# table they are the rows without a description up to 'Travel and Trade Abroad', mixed with hidden script perks
# (companions, debuffs, hardcore mode…), which the patterns below leave out.
CODEX_CATEGORY = bytes.fromhex('46ce11b01fda7a9a')
CODEX_LAST = 'Travel and Trade Abroad'
_NOT_CODEX = re.compile(r"_|Player|Hardcore|ompanion|debuff|protection| attack|Recovery|Constants|Buff|^test|Theresa|"
                        r"OBSOLETE|pony| - |script|meta$|Weaponmaster|Always drunk|LimitSprint|lightImpacts|Mercy kill|"
                        r"Head shots|Invective|Negotiator|Amiable Customer|Horsenip|Donor|Trafficker|Basic law", re.I)


def load_codex():
    """[(guid, name)] of the codex entries (see CODEX_LAST); empty without the perk table."""
    path = _table('perks.csv')
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            n = row.get('name', '')
            if not row.get('description') and not n.startswith(('BS recipe', 'Alch recipe', 'Combo ')) and not _NOT_CODEX.search(n):
                out.append((uuid.UUID(row['id']), n))
            if n == CODEX_LAST:
                break
    return out


def recipe_groups():
    """{group: [(kind, guid, name)]} with the groups of recipe_group()."""
    out = {}
    for kind, rows in load_recipes().items():
        for g, n in rows:
            out.setdefault(recipe_group(kind, n), []).append((kind, g, n))
    return out


def load_combos():
    """[(guid, name)] of the combos, one per move: its 'meta' entry when it has one (the form a learnt Mittlehau took
    in save399), otherwise the plain one (a learnt Zvedak loktem, which has no meta entry)."""
    path = _table('perks.csv')
    if not os.path.exists(path):
        return []
    rows = {}
    with open(path, encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            n = row.get('name', '')
            if n.startswith('Combo '):
                rows[n[6:]] = uuid.UUID(row['id'])
    out = []
    for n, g in sorted(rows.items()):
        if n.endswith(' meta'):
            continue
        out.append((rows.get(n + ' meta', g), n))
    return out


SAVE_DIRS = ('sdimg_playline0', 'sdimg_sce_bu_playline0')
ATTRIBUTE_MAX_XP = 3_500_000
# The skills the PS5 shows (Skills + Combat tabs), with their English names in the game (the page translates them).
VISIBLE_SKILLS = {
    'alchemy': 'Alchemy', 'craftsmanship': 'Craftsmanship', 'drinking': 'Drinking', 'horsemanship': 'Horsemanship',
    'houndmaster': 'Houndmaster', 'scholarship': 'Scholarship', 'stealth': 'Stealth',
    'survival': 'Survival', 'thievery': 'Thievery',
    'warfare': 'Warfare', 'swords': 'Swords', 'heavy_weapons': 'Heavy Weapons', 'polearms': 'Polearms',
    'unarmed': 'Unarmed', 'marksmanship': 'Marksmanship',
}
COMBAT_SKILLS = ('warfare', 'swords', 'heavy_weapons', 'polearms', 'unarmed', 'marksmanship')
VISIBLE_ATTRIBUTES = {'strength': 'Strength', 'agility': 'Agility', 'vitality': 'Vitality', 'speech': 'Speech'}     # provisional: 2.2M showed 28; test03 measures 2.6M-4.5M


# ---- item names (optional local table)
def load_catalog():
    path = _table('items.csv')
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return {r['id'].lower(): r['name'].replace('\\,', ',') for r in csv.DictReader(f)}


def load_item_info():
    """{guid: {description, price, weight, page}}: the description from the local item table, the rest from
    item_info.json (KCD2DB's public table; no pictures, only the address of each item's page)."""
    import html
    out = {}
    path = _table('items.csv')
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            for r in csv.DictReader(f):
                d = html.unescape(html.unescape((r.get('description') or '').replace('\\,', ','))).replace('\xa0', ' ')
                out[r['id'].lower()] = {'description': re.sub(r'\s*(<br\s*/?>|\\n)\s*', ' ', d).strip()}
    try:
        with open(os.path.join(HERE, 'item_info.json'), encoding='utf-8') as f:
            for g, (page, price, weight) in json.load(f)['items'].items():
                out.setdefault(g, {'description': ''}).update(
                    price=price, weight=weight, page='https://kcd2db.com' + page if page else '')
    except (OSError, ValueError):
        pass        # the card still shows the description
    return out


def load_item_categories():
    """{guid: category key} for the local item table, from item_categories' rules; empty without a table."""
    import item_categories
    path = _table('items.csv')
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return {r['id'].lower(): item_categories.category(r['name'].replace('\\,', ','), r.get('description', ''))
                for r in csv.DictReader(f)}


def resolve_item(spec, catalog):
    """NAME_OR_GUID[:AMOUNT] -> (uuid, name, amount or None)."""
    name, _, amount = spec.partition(':')
    amount = int(amount) if amount else None
    try:
        g = uuid.UUID(name)
        return g, catalog.get(str(g), '?'), amount
    except ValueError:
        pass
    exact = [(g, n) for g, n in catalog.items() if n.lower() == name.lower()]
    if len(exact) == 1:
        return uuid.UUID(exact[0][0]), exact[0][1], amount
    found = [(g, n) for g, n in catalog.items() if name.lower() in n.lower()]
    if len(found) == 1:
        return uuid.UUID(found[0][0]), found[0][1], amount
    if not found and not exact:
        raise SystemExit('no item matches %r (use the GUID, or `catalog --find`)' % name)
    opts = '\n  '.join('%s  %s' % (g, n) for g, n in (exact or found)[:20])
    raise SystemExit('%r matches several items; use the GUID:\n  %s' % (name, opts))


# ---- zip helpers
def save_member(zf, save):
    name = '%s/%s.whs' % (SAVE_DIRS[0], save)
    if name not in zf.namelist():
        raise SystemExit('%s not in the zip (see `list`)' % name)
    return name


def open_save(zf, save, tmpdir):
    path = os.path.join(tmpdir, save + '.whs')
    with open(path, 'wb') as f:
        f.write(zf.read(save_member(zf, save)))
    return KCD2Save(path)


# ---- reports
def fmt_xp(xp, points):
    lvl = levels.level_from(points, xp)
    return '%9d xp  (nivel >= %s)' % (xp, lvl if lvl is not None else '?')


def print_info(s):
    print('Groschen   :', s.groschen)
    print('Objetos    :', len(s.items()))
    print('Unlocks:', len(s.perk_entries()), '(perks + codex + recipes)')
    print('Atributos:')
    for k, v in s.attributes.items():
        print('  %-14s %s' % (kcd2.ATTRIBUTES.get(k, k), fmt_xp(v, levels.ATTRIBUTE_POINTS)))
    print('Habilidades:')
    sk = s.skills
    for k, n in kcd2.SKILLS.items():
        if k in sk:
            print('  %-14s %s' % (n, fmt_xp(sk[k], levels.SKILL_POINTS)))


def cmd_list(a):
    with zipfile.ZipFile(a.input) as zf:
        for n in zf.namelist():
            if n.startswith(SAVE_DIRS[0] + '/') and n.endswith('.whs'):
                print(n.split('/')[-1][:-4])


def cmd_info(a):
    with zipfile.ZipFile(a.input) as zf, tempfile.TemporaryDirectory() as tmp:
        print_info(open_save(zf, a.save, tmp))


def cmd_items(a):
    cat = load_catalog()
    with zipfile.ZipFile(a.input) as zf, tempfile.TemporaryDirectory() as tmp:
        s = open_save(zf, a.save, tmp)
        for it in s.items():
            name = cat.get(str(it.cls), '?')
            if a.find and a.find.lower() not in name.lower():
                continue
            print('%-40s %s  cantidad=%s' % (name[:40], it.cls, it.amount))


def cmd_catalog(a):
    cat = load_catalog()
    if not cat:
        raise SystemExit('no local item table at %s' % _table('items.csv'))
    for g, n in sorted(cat.items(), key=lambda kv: kv[1]):
        if not a.find or a.find.lower() in n.lower():
            print(g, n)


def apply_changes(input_zip, output_zip, save, changes, catalog=None):
    """Apply `changes` to one save of a decrypted zip and write a new zip. Returns the log lines.

    changes keys (all optional): groschen (float), skills {name: xp}, attributes {name: xp},
    max_skills (bool), max_attributes (bool), add_items [(guid, amount or None)],
    perk_points {skill name: unspent points}, attribute_perk_points {attribute name: points},
    vitals {name: value}, unlock_recipes ['blacksmithing', 'alchemy'].
    """
    if os.path.abspath(input_zip) == os.path.abspath(output_zip):
        raise ValueError('the output must be a new file')
    catalog = catalog if catalog is not None else load_catalog()
    log = []
    with zipfile.ZipFile(input_zip) as zf, tempfile.TemporaryDirectory() as tmp:
        s = open_save(zf, save, tmp)
        if changes.get('groschen') is not None:
            old = s.groschen
            s.groschen = changes['groschen']
            log.append('groschen %s -> %s' % (old, s.groschen))
        rs = {v: k for k, v in kcd2.SKILLS.items()}
        ra = {v: k for k, v in kcd2.ATTRIBUTES.items()}
        sk = s.skills
        old_sk = {k: levels.skill_level(v) or levels.SKILL_BASE_LEVEL for k, v in sk.items()}
        if changes.get('max_skills'):
            for name in VISIBLE_SKILLS:
                k = rs[name]
                sk[k] = max(sk.get(k, 0), levels.SKILL_MAX_XP)
            log.append('all skills to the maximum (%d xp)' % levels.SKILL_MAX_XP)
        for name, xp in (changes.get('skills') or {}).items():
            if name not in rs:
                raise ValueError('unknown skill %r' % name)
            sk[rs[name]] = int(xp)
            log.append('skill %s = %d xp' % (name, int(xp)))
        kcd2.set_pairs(s, kcd2.F_SKILLS, sk)
        at = s.attributes
        old_at = {k: levels.attribute_level(v) or 1 for k, v in at.items()}
        if changes.get('max_attributes'):
            for k in (0, 1, 2, 3):
                at[k] = max(at.get(k, 0), ATTRIBUTE_MAX_XP)
            log.append('attributes to %d xp (EXPERIMENTAL)' % ATTRIBUTE_MAX_XP)
        for name, xp in (changes.get('attributes') or {}).items():
            if name not in ra:
                raise ValueError('unknown attribute %r' % name)
            at[ra[name]] = int(xp)
            log.append('attribute %s = %d xp' % (name, int(xp)))
        kcd2.set_pairs(s, kcd2.F_STATS, at)
        # A level gained in the game comes with a perk point for that skill or attribute; editing the xp alone
        # doesn't give it (the game only hands them out on a level-up), so add the points of the levels gained,
        # unless the change sets that skill's or attribute's points itself.
        if changes.get('level_up_points', True):
            for fid, now, before, names, own, base in (
                    (kcd2.PERK_POINTS_SKILLS, sk, old_sk, kcd2.SKILLS, changes.get('perk_points') or {}, levels.SKILL_BASE_LEVEL),
                    (kcd2.PERK_POINTS_ATTRS, at, old_at, kcd2.ATTRIBUTES, changes.get('attribute_perk_points') or {}, 1)):
                fn = levels.skill_level if fid == kcd2.PERK_POINTS_SKILLS else levels.attribute_level
                pts = kcd2.get_perk_points(s, fid)
                add = {}
                for k, xp in now.items():
                    name = names.get(k)
                    if name not in VISIBLE_SKILLS and name not in VISIBLE_ATTRIBUTES or name in own or k not in pts:
                        continue
                    gained = (fn(xp) or base) - before.get(k, base)
                    if gained > 0:
                        add[k] = min(kcd2.PERK_POINTS_MAX, pts.get(k, 0) + gained)
                        log.append('perk points %s +%d for the levels gained' % (name, gained))
                if add:
                    kcd2.set_perk_points(s, add, fid)
        if changes.get('perk_points'):
            pts = {}
            for name, n in changes['perk_points'].items():
                if name not in rs:
                    raise ValueError('unknown skill %r' % name)
                pts[rs[name]] = int(n)
                log.append('perk points %s = %d' % (name, int(n)))
            kcd2.set_perk_points(s, pts)
        main = (changes.get('attribute_perk_points') or {}).get('main_level')
        if main is not None:
            kcd2.set_main_level_points(s, main)
            kcd2.set_perk_points(s, {8: 0}, kcd2.PERK_POINTS_ATTRS)     # undo the first guess (it showed nothing)
            log.append('main level perk points = %d (field 125)' % int(main))
        if {k: v for k, v in (changes.get('attribute_perk_points') or {}).items() if k != 'main_level'}:
            pts = {}
            for name, n in changes['attribute_perk_points'].items():
                if name == 'main_level':
                    continue
                if name not in ra:
                    raise ValueError('unknown attribute %r' % name)
                pts[ra[name]] = int(n)
                log.append('attribute perk points %s = %d (EXPERIMENTAL)' % (name, int(n)))
            kcd2.set_perk_points(s, pts, kcd2.PERK_POINTS_ATTRS)
        if changes.get('vitals'):
            kcd2.set_vitals(s, changes['vitals'])
            log.append('vitals %s (EXPERIMENTAL)' % ', '.join('%s %g' % kv for kv in sorted(changes['vitals'].items())))
        if changes.get('carry_bonus') is not None:
            kcd2.set_carry_bonus(s, int(changes['carry_bonus']))
            log.append('carry weight: %s' % ('raised to the game\'s limit (%d)' % kcd2.CARRY_LIMIT if int(changes['carry_bonus']) else 'back to normal'))
        if changes.get('unlock_recipes'):
            for kind in changes['unlock_recipes']:
                if kind not in SAFE_RECIPE_GROUPS:
                    raise ValueError('%s recipes go in as the recipe papers, not straight into the save' % kind)
                rows = safe_recipes(kind)
                if not rows:
                    raise ValueError('there is no local recipe table (perks.csv)')
                n = sum(kcd2.add_unlock(s, kcd2.RECIPE_CATEGORY[kind], g) for g, _ in rows)
                log.append('%s recipes unlocked: %d new' % (kind, n))
        if changes.get('unlock_recipe_ids'):
            kinds = {g: k for k, rows in load_recipes().items() for g, _ in rows}
            n = 0
            for g in changes['unlock_recipe_ids']:
                g = uuid.UUID(str(g))
                if g not in kinds:
                    raise ValueError('unknown recipe %s' % g)
                n += kcd2.add_unlock(s, kcd2.RECIPE_CATEGORY[kinds[g]], g)
            log.append('recipes unlocked by id: %d new (EXPERIMENTAL)' % n)
        if changes.get('unlock_codex_ids'):
            n = sum(kcd2.add_unlock(s, CODEX_CATEGORY, uuid.UUID(str(g))) for g in changes['unlock_codex_ids'])
            log.append('codex entries unlocked: %d new (EXPERIMENTAL)' % n)
        elif changes.get('unlock_codex'):
            n = sum(kcd2.add_unlock(s, CODEX_CATEGORY, g) for g, _ in load_codex())
            log.append('codex entries unlocked: %d new (EXPERIMENTAL)' % n)
        if changes.get('trophies'):
            import trophies
            vals = trophies.stats_for(changes['trophies'], kcd2.get_stats(s))
            kcd2.set_stats(s, vals)
            log.append('trophies prepared: %s; stats %s (EXPERIMENTAL)' % (', '.join(changes['trophies']),
                       ', '.join('%s=%d' % kv for kv in sorted(vals.items())) or 'none needed'))
        if changes.get('unlock_combos'):
            n = sum(kcd2.add_unlock(s, kcd2.COMBO_CATEGORY, g) for g, _ in load_combos())
            log.append('combos learnt: %d new' % n)
        if changes.get('unlock_fast_travel'):
            n = kcd2.discover_all_places(s)
            log.append('map places discovered for fast travel: %d new (EXPERIMENTAL)' % n)
        if changes.get('reveal_map'):
            log.append('map fog cleared: %s (EXPERIMENTAL)' % ', '.join(kcd2.reveal_map(s)))
        if changes.get('repair_equipped'):
            fixed = [i for i in s.items() if i.equipped and i.repair()]
            log.append('equipment worn repaired and cleaned: %d items (EXPERIMENTAL)' % len(fixed))
        for g, amount in changes.get('add_items') or []:
            g = uuid.UUID(str(g))
            like = next((i for i in s.items() if i.cls == g), None)
            if like is not None:          # copying one you already have is what loaded on a PS5 (linen, 21 Dec 2026)
                if like.amount is not None or amount is None:     # stackable: one copy with the amount
                    s.add_item_like(like, amount=amount)
                else:                                            # each one is its own entry in the save
                    if amount > 100:
                        raise ValueError('at most 100 at a time of an item that does not stack')
                    for _ in range(amount):
                        s.add_item_like(like)
                how = 'copied from the one you have'
            else:
                s.add_item(g, amount)
                how = 'EXPERIMENTAL'
            log.append('item added: %s%s (%s)' % (catalog.get(str(g), g), '' if amount is None else ' x%d' % amount, how))
        edited = s.save(os.path.join(tmp, 'edited.whs'))
        KCD2Save(edited)                    # the edited save must read back
        data = open(edited, 'rb').read()
        targets = {'%s/%s.whs' % (d, save) for d in SAVE_DIRS}
        with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_STORED) as out:
            for info in zf.infolist():
                out.writestr(info, data if info.filename in targets else zf.read(info.filename))
    return log


def cmd_edit(a):
    cat = load_catalog()
    adds = [resolve_item(x, cat) for x in a.add_item or []]
    changes = {
        'groschen': a.groschen,
        'max_skills': a.max_skills,
        'max_attributes': a.max_attributes,
        'skills': {k: v for k, v in (x.split('=') for x in a.skill or [])},
        'attributes': {k: v for k, v in (x.split('=') for x in a.attribute or [])},
        'add_items': [(g, amount) for g, _, amount in adds],
        'perk_points': {k: v for k, v in (x.split('=') for x in a.perk_points or [])},
    }
    try:
        log = apply_changes(a.input, a.output, a.save, changes, cat)
    except ValueError as e:
        raise SystemExit(str(e))
    for line in log:
        print(' -', line)
    print('escrito', a.output)


def main(argv=None):
    p = argparse.ArgumentParser(prog='kcd2edit', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    x = sub.add_parser('list'); x.add_argument('input'); x.set_defaults(fn=cmd_list)
    x = sub.add_parser('info'); x.add_argument('input'); x.add_argument('--save', required=True); x.set_defaults(fn=cmd_info)
    x = sub.add_parser('items'); x.add_argument('input'); x.add_argument('--save', required=True); x.add_argument('--find')
    x.set_defaults(fn=cmd_items)
    x = sub.add_parser('catalog'); x.add_argument('--find'); x.set_defaults(fn=cmd_catalog)
    x = sub.add_parser('edit'); x.add_argument('input'); x.add_argument('output'); x.add_argument('--save', required=True)
    x.add_argument('--groschen', type=float)
    x.add_argument('--max-skills', action='store_true')
    x.add_argument('--skill', action='append')
    x.add_argument('--max-attributes', action='store_true')
    x.add_argument('--attribute', action='append')
    x.add_argument('--add-item', action='append')
    x.add_argument('--perk-points', action='append')
    x.set_defaults(fn=cmd_edit)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == '__main__':
    main()
