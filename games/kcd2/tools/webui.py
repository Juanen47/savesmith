"""Local web interface for the KCD2 save editor.

    python -I tools/webui.py [--port 8765] [--no-browser]

Serves ui/ and a small JSON API on 127.0.0.1 only. It reads decrypted zips from the project folder and out/, and
writes edited zips to out/ (never over an input). Requests must come from the page itself: the Host header must be
the local address, and every POST needs the X-KCD2 header (a page on another site can't send it without a CORS
preflight, which this server never answers).
"""
import argparse
import datetime as dt
import json
import os
import re
import struct
import sys
import tempfile
import unicodedata
import threading
import urllib.parse
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kcd2_ps5 import GAME  # noqa: E402  (also puts core/ on the path)
import flows as F  # noqa: E402
import kcd2  # noqa: E402
import kcd2edit as E  # noqa: E402
import levels  # noqa: E402
import ps5link as L  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..'))
UI = os.path.join(ROOT, 'ui')
OUT = os.path.join(str(L.DATA), 'edited', 'kcd2')   # edited copies of zips that didn't come from a PS5 download
TYPES = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
         '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png',
         '.json': 'application/json; charset=utf-8'}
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
def _is_save_zip(p):
    try:
        with zipfile.ZipFile(p) as z:
            return any(m.startswith(E.SAVE_DIRS[0] + '/') for m in z.namelist())
    except (zipfile.BadZipFile, OSError):
        return False


def zip_entries():
    """[(id, path, kind)] of the decrypted zips Savesmith may open: the project folder and out/ ('file'/'edited'), and
    the PS5 downloads in ~/Documents/Savesmith ('ps5'/'ps5-edited'). Ids are what the page sends back."""
    found = []
    for d, kind in ((ROOT, 'file'), (OUT, 'edited')):
        if os.path.isdir(d):
            for n in sorted(os.listdir(d)):
                p = os.path.join(d, n)
                if n.lower().endswith('.zip') and os.path.isfile(p) and _is_save_zip(p):
                    found.append((os.path.relpath(p, ROOT).replace('\\', '/'), p, kind))
    for lib in F.libraries(GAME):
        stamp = os.path.basename(lib['library'])
        for p, kind in ([(lib['zip'], 'ps5')] if lib['zip'] else []) + [(e, 'ps5-edited') for e in lib['edited']]:
            found.append(('ps5:%s/%s' % (stamp, os.path.basename(p)), p, kind))
    return found


def zip_paths():
    return [p for _, p, _ in zip_entries()]


def checked_zip(zid):
    """Map a zip id from the page back to a listed file (no other path is accepted)."""
    for i, p, _ in zip_entries():
        if i == zid:
            return p
    raise LookupError('zip not found: %s' % zid)


def library_of(path):
    """The Savesmith download folder a zip belongs to, or None."""
    d = os.path.dirname(os.path.abspath(path))
    root = os.path.abspath(str(L.downloads_root(GAME.id)))
    return d if os.path.dirname(d) == root and (os.path.isfile(os.path.join(d, 'savesmith.json')) or os.path.isfile(os.path.join(d, 'forja.json'))) else None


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
    path = checked_zip(body['zip'])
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
    lib = library_of(path)
    if lib:
        out = os.path.join(lib, 'edited-%s-%s_dec.zip' % (save, stamp))
    else:
        os.makedirs(OUT, exist_ok=True)
        stem = re.sub(r'_dec$', '', os.path.splitext(os.path.basename(path))[0])
        out = os.path.join(OUT, '%s_%s_%s_dec.zip' % (stem, save, stamp))
    log = E.apply_changes(path, out, save, changes, _catalog)
    zid = next((i for i, p, _ in zip_entries() if os.path.abspath(p) == os.path.abspath(out)), None)
    return {'output': out if lib else os.path.relpath(out, ROOT).replace('\\', '/'), 'zip': zid, 'log': log,
            'library': os.path.basename(lib) if lib else None}


# ---- PS5 and GarlicSaves actions
FLOWS = F.Flows(GAME)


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


def _library_dir(stamp):
    for lib in F.libraries(GAME):
        if os.path.basename(lib['library']) == stamp:
            return lib['library']
    raise LookupError('download not found')


def _send_back(body):
    edited = checked_zip(body['zip'])
    lib = library_of(edited)
    if not lib or not os.path.basename(edited).startswith('edited-'):
        raise ValueError('only an edited save from a PS5 download can be sent back')
    return FLOWS.send(lib, edited)


ACTIONS = {
    '/api/garlic/signin': lambda b: FLOWS.sign_in(),
    '/api/garlic/signout': lambda b: FLOWS.sign_out(),
    '/api/ps5/discover': lambda b: FLOWS.discover(b.get('target') or None),
    '/api/ps5/select': lambda b: FLOWS.select(str(b['hostId'])),
    '/api/ps5/pair': lambda b: FLOWS.pair(),
    '/api/ps5/use-gt-pairing': lambda b: FLOWS.copy_pairing(),
    '/api/ps5/download': lambda b: FLOWS.start_download(),
    '/api/ps5/choose': lambda b: FLOWS.choose(int(b['entryId'])),
    '/api/ps5/cancel': lambda b: FLOWS.cancel(),
    '/api/ps5/deleted': lambda b: FLOWS.save_deleted(),
    '/api/ps5/decrypt': lambda b: FLOWS.decrypt_library(_library_dir(str(b['library']))),
    '/api/ps5/send': _send_back,
    '/api/tables/download': _download_tables,
}


# ---- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = 'kcd2edit'

    def log_message(self, fmt, *args):
        sys.stderr.write('[webui] %s\n' % (fmt % args))

    def _host_ok(self):
        host = (self.headers.get('Host') or '').split(':')[0]
        return host in ('127.0.0.1', 'localhost')

    def _send(self, code, body, ctype='application/json; charset=utf-8'):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {'error': 'forbidden'})
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        try:
            if u.path == '/api/zips':
                return self._send(200, [{'zip': i, 'name': os.path.basename(p), 'size': os.path.getsize(p), 'kind': k,
                                         'edited': k in ('edited', 'ps5-edited')} for i, p, k in zip_entries()])
            if u.path == '/api/state':
                return self._send(200, FLOWS.state())
            if u.path == '/api/saves':
                return self._send(200, list_saves(checked_zip(q.get('zip', ''))))
            if u.path == '/api/save':
                return self._send(200, save_model(load(checked_zip(q.get('zip', '')), q.get('save', ''))))
            if u.path == '/api/item':
                return self._send(200, _item_info.get(q.get('cls', '').lower(), {}))
            if u.path == '/api/catalog':
                term = _fold(q.get('q', '').strip())
                cat = q.get('cat', '')
                tr = _item_names(q.get('lang', 'en'))
                shown = lambda n: _fold(tr.get(n, n))
                hits = [{'cls': g, 'name': n, 'cat': _categories.get(g, 'misc')} for g, n in _catalog.items()
                        if (term or cat) and (term in _fold(n) or term in shown(n) or term == g)
                        and (not cat or _categories.get(g, 'misc') == cat)]
                hits.sort(key=lambda h: (not shown(h['name']).startswith(term), shown(h['name'])))
                return self._send(200, {'available': bool(_catalog), 'items': hits[:60], 'total': len(hits)})
        except (LookupError, ValueError, SystemExit) as e:
            return self._send(400, {'error': str(e)})
        name = 'index.html' if u.path in ('/', '') else u.path.lstrip('/')
        p = os.path.abspath(os.path.join(UI, name))
        if not p.startswith(UI + os.sep) or not os.path.isfile(p):
            return self._send(404, {'error': 'not found'})
        with open(p, 'rb') as f:
            return self._send(200, f.read(), TYPES.get(os.path.splitext(p)[1], 'application/octet-stream'))

    def do_POST(self):
        if not self._host_ok() or self.headers.get('X-KCD2') != '1':
            return self._send(403, {'error': 'forbidden'})
        n = int(self.headers.get('Content-Length') or 0)
        if n > 1_000_000:
            return self._send(413, {'error': 'too large'})
        try:
            body = json.loads(self.rfile.read(n) or b'{}')
            if self.path == '/api/export':
                return self._send(200, export(body))
            if self.path in ACTIONS:
                return self._send(200, {'ok': True, 'task': ACTIONS[self.path](body)})
        except F.Busy as e:
            return self._send(409, {'error': str(e)})
        except (LookupError, ValueError, KeyError, TypeError, SystemExit, RuntimeError, OSError) as e:
            return self._send(400, {'error': str(e)})
        return self._send(404, {'error': 'not found'})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true')
    a = ap.parse_args()
    srv = ThreadingHTTPServer(('127.0.0.1', a.port), Handler)
    url = 'http://127.0.0.1:%d/' % a.port
    print('Editor KCD2 en', url, '(Ctrl+C para salir)')
    if not a.no_browser:
        threading.Timer(0.5, webbrowser.open, (url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
