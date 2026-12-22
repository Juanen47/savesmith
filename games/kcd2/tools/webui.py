"""The KCD2 page's own API: reads saves and writes edited copies. core/webserver.py serves it at /kcd2/.

Edited copies of a PS5 download go in its folder; those of any other zip go to edited/kcd2 (never over an input).
"""
import datetime as dt
import json
import os
import re
import struct
import sys
import tempfile
import threading
import unicodedata
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kcd2_ps5 import GAME  # noqa: E402  (also puts core/ on the path)
from gamepage import Page, Zips  # noqa: E402
import kcd2  # noqa: E402
import kcd2edit as E  # noqa: E402
import levels  # noqa: E402
import ps5link as L  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..'))
UI = os.path.join(ROOT, 'ui')
OUT = os.path.join(str(L.DATA), 'edited', 'kcd2')   # edited copies of zips that didn't come from a PS5 download
REGIONS = {'trosecko': 'Trosky', 'kutnohorsko': 'Kuttenberg'}
SAVE_TYPES = {'ManualSave': 'Manual save', 'AutoSave': 'Autosave', 'ExitSave': 'Exit save',
              'PermanentSave': 'Permanent save'}

_cache = {}
_lock = threading.Lock()
import best_gear
import trophies
import recipes
import item_categories


def _load_tables():
    """(Re)load everything built from the item and perk tables."""
    global _item_info, _catalog, _best_gear, _combos, _categories, _recipes, _trophies, _crafting
    _catalog = E.load_catalog()
    _item_info = E.load_item_info()
    _best_gear = best_gear.resolve(_catalog)
    _trophies = trophies.resolve(_catalog)
    _combos = E.load_combos()
    _categories = E.load_item_categories()
    _recipes = E.load_recipes()
    _crafting = recipes.resolve(_catalog)


_load_tables()


def _download_tables(body):
    rows = E.download_tables()
    _load_tables()
    with _lock:
        _cache.clear()
    return {'rows': rows}


# ---- zips
ZIPS = Zips(GAME, ((ROOT, 'file'), (OUT, 'edited')))


def describe(xml):
    attrs = dict(re.findall(r'(\w+)="([^"]*)"', xml.split('>', 1)[0]))
    ui = attrs.get('UIDescription', '').split('|')
    hours = None
    try:
        hours = round(float(ui[7]), 1)
    except (IndexError, ValueError):
        pass
    t = int(attrs.get('SaveTime', '0') or 0)
    return {
        'type': SAVE_TYPES.get(attrs.get('SaveType'), attrs.get('SaveType', '?')),
        'id': attrs.get('SaveId'),
        'time': t,
        'when': dt.datetime.fromtimestamp(t).strftime('%d/%m/%Y %H:%M') if t else '',
        'region': REGIONS.get(attrs.get('LevelName'), attrs.get('LevelName', '')),
        'place': (ui[4].replace('location_', '') if len(ui) > 4 else ''),
        'hours': hours,
    }


def list_saves(path):
    out = []
    with zipfile.ZipFile(path) as z:
        for m in z.namelist():
            if not (m.startswith(E.SAVE_DIRS[0] + '/') and m.endswith('.whs')):
                continue
            with z.open(m) as f:
                head = f.read(8)
                n = struct.unpack('<I', head[4:8])[0]
                xml = f.read(n).decode('utf-8', 'replace')
            d = describe(xml)
            d['save'] = m.split('/')[-1][:-4]
            out.append(d)
    out.sort(key=lambda d: -d['time'])
    return out


def load(path, save):
    key = (path, os.path.getmtime(path), save)
    with _lock:
        if key in _cache:
            return _cache[key]
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
        s = E.open_save(z, save, tmp)
    with _lock:
        _cache.clear()          # keep one save in memory
        _cache[key] = s
    return s


def save_model(s):
    unlocked = {g for _, g in s.perk_entries()}
    sk = {kcd2.SKILLS[k]: v for k, v in s.skills.items() if k in kcd2.SKILLS}
    at = {kcd2.ATTRIBUTES[k]: v for k, v in s.attributes.items() if k in kcd2.ATTRIBUTES}

    def skill(name, label):
        xp = sk.get(name)
        lvl = levels.skill_level(xp) if xp is not None else levels.SKILL_BASE_LEVEL
        return {'name': name, 'label': label, 'xp': xp, 'level': max(lvl, levels.SKILL_BASE_LEVEL),
                'combat': name in E.COMBAT_SKILLS}

    items = []
    for it in s.items():
        items.append({'name': _catalog.get(str(it.cls), 'Unknown item'), 'cls': str(it.cls),
                      'amount': it.amount, 'cat': _categories.get(str(it.cls), 'misc'),
                      'equipped': it.equipped, 'wear': round(it.wear, 4), 'dirt': round(it.dirt, 4)})
    return {
        'groschen': s.groschen,
        'skills': [skill(n, l) for n, l in E.VISIBLE_SKILLS.items()],
        'attributes': [{'name': n, 'label': l, 'xp': at.get(n, 0), 'level': levels.attribute_level(at.get(n, 0))}
                       for n, l in E.VISIBLE_ATTRIBUTES.items()],
        'items': items,
        'bestGear': _best_gear,
        'tables': E.tables_available(),
        'keys': sorted(({'cls': g, 'name': n} for g, n in _catalog.items() if _categories.get(g) == 'keys'
                        and g not in {i['cls'] for i in items}), key=lambda k: k['name']),
        'combos': {'total': len(_combos), 'learnt': sum(1 for g, _ in _combos if g in unlocked)},
        'map': {'places': len(kcd2.map_places(s)), 'discovered': sum(1 for _, st in kcd2.map_places(s) if st == kcd2.PLACE_DISCOVERED),
                'explored': {k: round(v, 4) for k, v in kcd2.map_explored(s).items()}},
        'itemCategories': [k for k, _ in item_categories.CATEGORIES],
        'unlocks': len(s.perk_entries()),
        'perkPoints': {kcd2.SKILLS[k]: v for k, v in s.perk_points.items() if kcd2.SKILLS.get(k) in E.VISIBLE_SKILLS},
        'perkPointsMax': kcd2.PERK_POINTS_MAX,
        'vitals': s.vitals,
        'carryBonus': kcd2.get_carry_bonus(s),
        'carryLimit': kcd2.CARRY_LIMIT,
        'recipes': {k: {'total': len(v), 'unlocked': sum(1 for g, _ in v if g in unlocked)}
                    for k, v in ((k, E.safe_recipes(k)) for k in E.SAFE_RECIPE_GROUPS)},
        'trophies': _trophies,
        'crafting': _crafting,
        'stats': kcd2.get_stats(s),
        'recipePapers': [p for p in _best_gear.get('recipePapers', []) if p['cls'] not in {i['cls'] for i in items}],
        'attrPerkPoints': {kcd2.ATTRIBUTES[k]: v for k, v in kcd2.get_perk_points(s, kcd2.PERK_POINTS_ATTRS).items()
                           if kcd2.ATTRIBUTES.get(k) in E.VISIBLE_ATTRIBUTES} | {'main_level': kcd2.get_main_level_points(s)},
        'skillXp': {str(l): levels.skill_xp_to_write(l) for l in range(levels.SKILL_BASE_LEVEL, levels.MAX_LEVEL + 1)},
        'attributeXp': {str(l): levels.attribute_xp_to_write(l) for l in range(1, levels.MAX_LEVEL + 1)},
    }


def export(body):
    path = ZIPS.path(body['zip'])
    save = body['save']
    if not re.fullmatch(r'[a-z]+\d*', save or ''):
        raise ValueError('bad save name')
    ch = body.get('changes') or {}
    changes = {
        'groschen': ch.get('groschen'),
        'skills': {n: levels.skill_xp_to_write(l) for n, l in (ch.get('skills') or {}).items()},
        'attributes': {n: levels.attribute_xp_to_write(l) for n, l in (ch.get('attributes') or {}).items()},
        'add_items': [(i['cls'], i.get('amount')) for i in ch.get('addItems') or []],
        'perk_points': {n: int(v) for n, v in (ch.get('perkPoints') or {}).items()},
        'attribute_perk_points': {n: int(v) for n, v in (ch.get('attrPerkPoints') or {}).items()},
        'vitals': {n: float(v) for n, v in (ch.get('vitals') or {}).items()},
        'carry_bonus': None if ch.get('carryBonus') is None else int(ch['carryBonus']),
        'repair_equipped': bool(ch.get('repairEquipped')),
        'unlock_fast_travel': bool(ch.get('fastTravel')),
        'unlock_combos': bool(ch.get('combos')),
        'reveal_map': bool(ch.get('revealMap')),
        'trophies': [str(t) for t in ch.get('trophies') or []],
        'unlock_recipes': [k for k in ch.get('unlockRecipes') or [] if k in E.SAFE_RECIPE_GROUPS],
    }
    for n in changes['attribute_perk_points']:
        if n not in E.VISIBLE_ATTRIBUTES and n != 'main_level':
            raise ValueError('unknown attribute %s' % n)
    for n in changes['perk_points']:
        if n not in E.VISIBLE_SKILLS:
            raise ValueError('unknown skill %s' % n)
    for n in changes['skills']:
        if n not in E.VISIBLE_SKILLS:
            raise ValueError('unknown skill %s' % n)
    for n in changes['attributes']:
        if n not in E.VISIBLE_ATTRIBUTES:
            raise ValueError('unknown attribute %s' % n)
    stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S')
    lib = ZIPS.library_of(path)
    if lib:
        out = os.path.join(lib, 'edited-%s-%s_dec.zip' % (save, stamp))
    else:
        os.makedirs(OUT, exist_ok=True)
        stem = re.sub(r'_dec$', '', os.path.splitext(os.path.basename(path))[0])
        out = os.path.join(OUT, '%s_%s_%s_dec.zip' % (stem, save, stamp))
    log = E.apply_changes(path, out, save, changes, _catalog)
    zid = ZIPS.id_of(out)
    return {'output': out, 'zip': zid, 'log': log,
            'library': os.path.basename(lib) if lib else None}


_names_cache = {}


def _item_names(lang):
    """{English name: translated name} from ui/i18n/items.<lang>.json (Savesmith's translations); {} for English."""
    if not re.fullmatch(r'[a-z]{2}', lang or '') or lang == 'en':
        return {}
    if lang not in _names_cache:
        try:
            with open(os.path.join(UI, 'i18n', 'items.%s.json' % lang), encoding='utf-8') as f:
                _names_cache[lang] = json.load(f)
        except (OSError, ValueError):
            _names_cache[lang] = {}
    return _names_cache[lang]


def _fold(s):
    """Lower case without accents, so 'cafe' finds 'café'."""
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn')


def _find_items(q):
    term, cat = _fold(q.get('q', '').strip()), q.get('cat', '')
    tr = _item_names(q.get('lang', 'en'))
    shown = lambda n: _fold(tr.get(n, n))
    hits = [{'cls': g, 'name': n, 'cat': _categories.get(g, 'misc')} for g, n in _catalog.items()
            if (term or cat) and (term in _fold(n) or term in shown(n) or term == g)
            and (not cat or _categories.get(g, 'misc') == cat)]
    hits.sort(key=lambda h: (not shown(h['name']).startswith(term), shown(h['name'])))
    return {'available': bool(_catalog), 'items': hits[:60], 'total': len(hits)}


PAGE = Page(
    GAME, UI, ZIPS,
    gets={
        '/api/saves': lambda q: list_saves(ZIPS.path(q.get('zip', ''))),
        '/api/save': lambda q: save_model(load(ZIPS.path(q.get('zip', '')), q.get('save', ''))),
        '/api/item': lambda q: _item_info.get(q.get('cls', '').lower(), {}),
        '/api/catalog': _find_items,
    },
    posts={'/api/export': export, '/api/tables/download': _download_tables},
)
