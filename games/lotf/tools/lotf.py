"""Lords of the Fallen from the command line.

    python games/lotf/tools/lotf.py download           download and decrypt the save (the PS5 must be paired already)
    python games/lotf/tools/lotf.py decrypt            decrypt the last download again
    python games/lotf/tools/lotf.py show [ZIP]         list the characters of a decrypted zip (the last download)
    python games/lotf/tools/lotf.py edit SLOT [vigor=N] [add=ITEM[+LEVEL] ...]
                                                       edited copy of the last download; ITEM is an id of items.json
    python games/lotf/tools/lotf.py send ZIP           encrypt an edited copy and send it to the PS5
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lotf_ps5 import GAME  # noqa: E402
import lotf_edit as E  # noqa: E402
import lotf_save as S  # noqa: E402
import flows as F  # noqa: E402


def _wait(fl, on_stage=None):
    last = None
    while True:
        t = fl.state()['task']
        now = (t['stage'], t['message'])
        if now != last:
            print('%s: %s' % now, flush=True)
            if on_stage and (last or ('',))[0] != now[0]:
                on_stage(now[0])
            last = now
        if not t['running']:
            if t['error']:
                raise SystemExit('error (%s): %s' % (t['code'], t['error']))
            return t
        time.sleep(0.5)


def _last():
    path = next((lib['zip'] for lib in F.libraries(GAME) if lib['zip']), None)
    if not path:
        raise SystemExit('no decrypted save yet')
    return path


def show(path=None):
    for slot, images in E.copies(path or _last()).items():
        last = E.newest(images)[0]
        for image, b in images.items():
            c = S.character(b)
            print('%s: %s, %d min %d s played, saved %s%s' % (image, c.name, *divmod(c.seconds, 60), c.date,
                                                              ' (newest)' if image == last else ''))
            print('   ' + ', '.join('%s %d' % kv for kv in c.stats.items()))


def _change(args):
    """The change that arguments like vigor=100 add=WPN_PLA_SS_KnightSword+10 ask for."""
    vigor, items = None, []
    for a in args:
        key, _, value = a.partition('=')
        if key == 'vigor':
            vigor = int(value)
        elif key == 'add':
            asset, _, level = value.partition('+')
            if asset not in E.ITEMS or int(level or 0) > E.ITEMS[asset][2]:
                raise SystemExit('unknown item or level: %s' % value)
            items.append((asset, 1, int(level or 0)))
        else:
            raise SystemExit(__doc__)

    def change(b):
        b = b if vigor is None else S.with_vigor(b, vigor)
        return S.with_items(b, items)
    return change


def main(cmd='', *args):
    if cmd == 'download' and not args:
        fl = F.Flows(GAME)
        fl.discover()
        _wait(fl)
        fl.start_download()
        show(_wait(fl)['result']['zip'])
    elif cmd == 'decrypt' and not args:
        fl = F.Flows(GAME)
        fl.decrypt_library(F.libraries(GAME)[0]['library'])
        show(_wait(fl)['result']['zip'])
    elif cmd == 'show' and len(args) < 2:
        show(*args)
    elif cmd == 'edit' and len(args) > 1:
        out = E.write_copy(_last(), args[0], _change(args[1:]))
        print(out)
        show(out)
    elif cmd == 'send' and len(args) == 1:
        fl = F.Flows(GAME)
        fl.discover()
        _wait(fl)

        def on_stage(stage):
            if stage == 'delete_save':
                input('Press Enter once the saves are deleted on the PS5: ')
                fl.save_deleted()
        fl.send(os.path.dirname(os.path.abspath(args[0])), args[0])
        _wait(fl, on_stage)
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main(*sys.argv[1:])
