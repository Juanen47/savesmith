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

with open(os.path.join(HERE, 'goods.json'), encoding='utf-8') as _f:
    # {category: {'max': most a character may hold of each, 'items': {name: ID}}}
    CATEGORIES = json.load(_f)
GOODS = {i: {'id': i, 'name': n, 'cat': c, 'max': v['max']} for c, v in CATEGORIES.items() for n, i in v['items'].items()}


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
    try:
        held = {h & 0x0FFFFFFF: n for _, h, n, _ in S.bag(b, c) if h & 0xF0000000 == S.GOODS}
        items_ok = True
    except S.FormatError:
        held, items_ok = {}, False
    return {
        'problems': list(c.problems), 'runes': c.runes, 'runesMax': S.MAX_RUNES, 'level': c.level,
        'attributes': [{'name': n, 'label': n.capitalize(), 'level': v, 'safe': n in S.SAFE_ATTRIBUTES}
                       for n, v in c.attributes.items()],
        'itemsOk': items_ok,
        'categories': list(CATEGORIES),
        'goods': [{**g, 'held': held.get(g['id'], 0)} for g in GOODS.values()],
    }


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
        for i in ch.get('goods') or []:
            g, n = GOODS.get(int(i['id'])), int(i['amount'])
            if not g:
                raise ValueError('unknown item')
            b = S.with_goods(b, slot, g['id'], n, g['max'])
            log.append('%s ×%d' % (g['name'], n))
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
