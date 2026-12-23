"""The Lords of the Fallen page's own API: characters of a save and edited copies. core/webserver.py serves it at /lotf/."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lotf_ps5 import GAME  # noqa: E402  (also puts core/ on the path)
from gamepage import Page, Zips  # noqa: E402
import lotf_edit as E  # noqa: E402
import lotf_save as S  # noqa: E402
import lotf_trophies as T  # noqa: E402

ZIPS = Zips(GAME)


def _saves(q):
    """The characters, each as its newest copy; one Savesmith can't read is listed with ok false."""
    out = []
    for slot, images in E.copies(ZIPS.path(q.get('zip', ''))).items():
        try:
            c = E.newest(images)[1]
            out.append({'save': slot, 'name': c.name, 'level': c.stats['level'], 'hours': c.seconds / 3600, 'ok': True})
        except S.FormatError:
            out.append({'save': slot, 'name': 'Save%s' % slot, 'level': None, 'hours': None, 'ok': False})
    return out


def _save(q):
    images = E.copies(ZIPS.path(q.get('zip', ''))).get(q.get('save', ''))
    if not images:
        raise LookupError('no character in that slot')
    try:
        image, c = E.newest(images)
    except S.FormatError as e:
        return {'problems': [str(e)]}
    try:
        trophies = T.read(T.flags(images[image]), c.stats['level'])
    except S.FormatError:                       # the vigor can still be edited
        trophies = None
    try:
        held = {i[0] for i in S.inventory(images[image])}
        gear = [{'id': k, 'name': n, 'category': cat, 'up': top, 'held': k in held} for k, (n, cat, top) in E.ITEMS.items()]
    except S.FormatError:
        gear = None
    return {'problems': [], 'level': c.stats['level'], 'vigor': c.stats['vigor'], 'vigorMax': S.MAX_VIGOR,
            'trophies': trophies, 'gear': gear, **_more(images[image], c.stats)}


def _more(b, stats):
    """Attributes, fragments of the Sanguinarix and whether the best build is on; None where the save doesn't fit."""
    try:
        worn, have = S.equipped(b), {i[0]: i[1] for i in S.inventory(b)}
        build = all(worn.get(k) == a for k, a in E.BUILD.items())
        return {'attributes': {k: stats[k] for k in S.ATTRIBUTES}, 'attributeMax': S.MAX_ATTRIBUTE, 'build': build,
                'fragments': have.get(E.FRAGMENT, 0), 'fragmentMax': E.MAX_FRAGMENTS}
    except S.FormatError:
        return {'attributes': None, 'build': None, 'fragments': None}


def export(body):
    path, slot, c = ZIPS.path(body['zip']), str(body['save']), body.get('changes') or {}
    vigor, gear, upgraded = c.get('vigor'), list(dict.fromkeys(c.get('gear') or [])), bool(c.get('upgraded'))
    attrs = {k: int(v) for k, v in (c.get('attributes') or {}).items()}
    build, fragments, marks = bool(c.get('build')), c.get('fragments'), list(dict.fromkeys(c.get('trophies') or []))
    if any(m not in T.MARK and m != 'bosses' for m in marks):
        raise ValueError('unknown trophy')
    if vigor is None and fragments is None and not (gear or attrs or build or marks):
        raise ValueError('no changes')
    if any(g not in E.ITEMS for g in gear):
        raise ValueError('unknown item')
    images = E.copies(path).get(slot)
    if not images:
        raise LookupError('no character in that slot')
    old, log = E.newest(images)[1].stats['vigor'], []
    if vigor is not None:
        log.append('Vigor: %d → %d' % (old, int(vigor)))
    if gear:
        log.append('Weapons and armour added: %d' % len(gear))

    if attrs:
        log.append('Attributes: %s' % ', '.join('%s %d' % i for i in attrs.items()))
    if build:
        log.append('Best build, every attribute at %d' % S.MAX_ATTRIBUTE)
    if fragments is not None:
        log.append('Saintly Quintessence: %d' % int(fragments))
    if marks:
        log.append('Trophies marked: %s' % ', '.join(marks))

    def change(b):
        b = b if vigor is None else S.with_vigor(b, int(vigor))
        b = S.with_attributes(b, attrs) if attrs else b
        b = E.with_build(b) if build else b                 # first: its weapons go upgraded
        b = E.with_gear(b, gear, upgraded) if gear else b
        b = b if fragments is None else E.with_fragments(b, int(fragments))
        return T.with_marks(b, marks) if marks else b
    out = E.write_copy(path, slot, change)
    return {'output': out, 'zip': ZIPS.id_of(out), 'log': log,
            'library': os.path.basename(ZIPS.library_of(out) or '')}


PAGE = Page(GAME, os.path.join(HERE, '..', 'ui'), ZIPS, gets={'/api/saves': _saves, '/api/save': _save},
            posts={'/api/export': export})
