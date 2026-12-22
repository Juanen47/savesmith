"""The Elden Ring page's own API: characters of a save and edited copies. core/webserver.py serves it at /eldenring/."""
import datetime as dt
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from er_ps5 import GAME  # noqa: E402  (also puts core/ on the path)
from gamepage import Page, Zips  # noqa: E402
import er_edit  # noqa: E402
import er_save as S  # noqa: E402

ZIPS = Zips(GAME)
CLASSES = ('Vagabond', 'Warrior', 'Hero', 'Bandit', 'Astrologer', 'Prophet', 'Confessor', 'Samurai', 'Prisoner', 'Wretched')

with open(os.path.join(HERE, 'items.json'), encoding='utf-8') as _f:
    # {category: {'tab', 'items': {name: [full ID, most a character may hold, highest upgrade if any]}}}
    CATEGORIES = json.load(_f)
ITEMS = {row[0]: {'id': row[0], 'name': n, 'cat': c, 'max': row[1], 'up': row[2] if len(row) > 2 else 0}
         for c, v in CATEGORIES.items() for n, row in v['items'].items()}
with open(os.path.join(HERE, 'world.json'), encoding='utf-8') as _f:
    WORLD = json.load(_f)                       # event flags of the map and the sites of grace
BLOCKS = {int(k): v for k, v in WORLD['blocks'].items()}


def _held(b, c):
    """{ID in items.json: how many the character holds}, whatever their upgrade or affinity."""
    out = {}
    for item, n in S.held(b, c).items():
        if item not in ITEMS and item >> 28 == S.WEAPON:
            item -= item % 10000
        elif item not in ITEMS and item >= S.GOOD << 28 | 200_000 and item - item % 100 + 24 in ITEMS:   # spirit ash + upgrade
            item = item - item % 100 + 24
        if item in ITEMS:
            out[item] = out.get(item, 0) + n
    return out


def _topped(b, c):
    """The weapons and spirit ashes held with their highest upgrade."""
    out = set()
    for item in S.held(b, c):
        base = item - item % 10000 if item >> 28 == S.WEAPON else item - item % 100 + 24
        i = ITEMS.get(base)
        if i and i['up'] and item % 100 == (base + i['up']) % 100:
            out.add(base)
    return out


def _saves(q):
    """The characters, shown by the page where other games show their saves."""
    path = ZIPS.path(q.get('zip', ''))
    b = er_edit.read(path)
    with zipfile.ZipFile(path) as z:
        when = dt.datetime(*z.getinfo(GAME.main + '/memory.dat').date_time)
    return [{'save': str(c.slot), 'name': c.name, 'level': c.level, 'hours': c.seconds / 3600,
             'class': CLASSES[k] if (k := b[c.offset + S.P_CLASS]) < len(CLASSES) else '',
             'when': when.strftime('%d/%m/%Y %H:%M'), 'ok': not c.problems} for c in S.characters(b)]


def _character(b, slot):
    c = next((c for c in S.characters(b) if c.slot == slot), None)
    if not c:
        raise LookupError('no character in slot %d' % slot)
    return c


def _save(q):
    b = er_edit.read(ZIPS.path(q.get('zip', '')))
    c = _character(b, int(q.get('save', '')))
    world, flask, limits = None, None, {}
    try:
        held, items_ok, topped = _held(b, c), True, _topped(b, c)
        every = S.held(b, c)
        flask, limits = S.flasks(b, c), _limits(b, c)
        on = S.flags_on(b, c, [f for v in WORLD['map'].values() for f in v]
                        + [f for g in WORLD['graces'].values() for f in g['flags']], BLOCKS)
        world = {'map': {**{k: on.issuperset(v) and every.keys() >= set(WORLD['fragments'][k]) for k, v in WORLD['map'].items()},
                         'fog': S.fog_cleared(b, c)},
                 'graces': [{'name': n, 'shadow': g['shadow'], 'total': len(g['flags']), 'on': len(on.intersection(g['flags']))}
                            for n, g in WORLD['graces'].items()]}
    except S.FormatError:
        held, items_ok, topped = {}, False, set()
    return {
        'problems': list(c.problems), 'runes': c.runes, 'runesMax': S.MAX_RUNES, 'level': c.level,
        'attributes': [{'name': n, 'label': n.capitalize(), 'level': v, 'safe': n in S.SAFE_ATTRIBUTES}
                       for n, v in c.attributes.items()],
        'itemsOk': items_ok, 'world': world,
        'flask': flask and {'charges': flask[0], 'level': flask[1]},
        'categories': [{'name': c, 'tab': v['tab']} for c, v in CATEGORIES.items()],
        'items': [{**i, 'held': held.get(i['id'], 0), 'max': limits.get(i['id'], i['max']), 'topped': i['id'] in topped}
                  for i in ITEMS.values()],
    }


def _limits(b, c):
    """{ID: most that is any use}: only the seeds and tears the flasks still need."""
    return dict(zip((S.GOOD << 28 | 10010, S.GOOD << 28 | 10020), S.flask_upgrades(b, c)))


def _add_items(b, slot, wanted, log):
    c = _character(b, slot)
    held, limits, rows = _held(b, c), _limits(b, c), []
    for w in wanted:
        i, n = ITEMS.get(int(w['id'])), int(w['amount'])
        if not i or not 0 < n <= limits.get(i['id'], i['max']) - held.get(i['id'], 0):
            raise ValueError('unknown item or too many of it')
        up = i['up'] if w.get('upgraded') else 0
        # goods and ammunition go on top of what is held, so their limit is the full one
        rows.append((i['id'] + up, n, i['max']))
        log.append('%s%s ×%d' % (i['name'], ' +%d' % up if up else '', n))
    return S.with_items(b, slot, rows)


def export(body):
    path, slot, ch = ZIPS.path(body['zip']), int(body['save']), body.get('changes') or {}
    log = []

    def change(b):
        c = _character(b, slot)
        for name, v in (ch.get('attributes') or {}).items():
            b = S.with_attribute(b, slot, str(name), int(v))
            log.append('%s: level %d → %d' % (name.capitalize(), c.attributes[name], int(v)))
        if ch.get('runes') is not None:
            b = S.with_runes(b, slot, int(ch['runes']))
            log.append('Runes: %d → %d' % (c.runes, int(ch['runes'])))
        flags = []
        for m in ch.get('map') or []:
            if m == 'fog':
                b = S.without_fog(b, slot)
                log.append('Map: fog cleared')
                continue
            flags += WORLD['map'][m]
            held = S.held(b, _character(b, slot))
            b = S.with_items(b, slot, [(i, 1, 1) for i in WORLD['fragments'][m] if i not in held])
            log.append('Map: %s, with its fragments' % {'base': 'Lands Between', 'shadow': 'Land of Shadow'}[m])
        for region in ch.get('graces') or []:
            flags += WORLD['graces'][region]['flags']
            log.append('Sites of grace: %s' % region)
        if flags:
            b = S.with_flags(b, slot, flags, BLOCKS)
        if 'shadow' in (ch.get('map') or []):
            b = S.with_shadow_view(b, slot)
        if ch.get('items'):
            b = _add_items(b, slot, ch['items'], log)
        if not log:
            raise ValueError('no changes')
        after = _character(b, slot)
        if after.problems:
            raise ValueError('the edited character does not pass the checks: ' + ', '.join(after.problems))
        return b
    out = er_edit.write_copy(path, change)
    return {'output': out, 'zip': ZIPS.id_of(out), 'log': log, 'library': os.path.basename(ZIPS.library_of(out))}


PAGE = Page(GAME, os.path.join(HERE, '..', 'ui'), ZIPS, gets={'/api/saves': _saves, '/api/save': _save},
            posts={'/api/export': export})
