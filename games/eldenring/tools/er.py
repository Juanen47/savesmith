"""Elden Ring from the command line. The page (er_web.py) does the same.

    python games/eldenring/tools/er.py download      download and decrypt the save (the PS5 must be paired already)
    python games/eldenring/tools/er.py show [ZIP]    list the characters of a decrypted zip (the last download)
    python games/eldenring/tools/er.py edit SLOT runes=N strength=N goods=ID:AMOUNT …
                                                    edited copy of the last download
    python games/eldenring/tools/er.py send ZIP      encrypt an edited copy and send it to the PS5
"""
import os
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from er_ps5 import GAME  # noqa: E402
import er_edit  # noqa: E402
import er_save  # noqa: E402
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
            return t
        time.sleep(0.5)


def download():
    fl = F.Flows(GAME)
    fl.discover()
    t = _wait(fl)
    if not t['error']:
        fl.start_download()
        t = _wait(fl)
    if t['error']:
        raise SystemExit('error (%s): %s' % (t['code'], t['error']))
    show(t['result']['zip'])


def edit(change):
    """An edited copy of the last download."""
    lib = next((x for x in F.libraries(GAME) if x['zip']), None)
    if not lib:
        raise SystemExit('no decrypted save yet')
    out = er_edit.write_copy(lib['zip'], change)
    print(out)
    show(out)


def send(path):
    fl = F.Flows(GAME)
    fl.discover()
    t = _wait(fl)
    if not t['error']:
        def on_stage(stage):
            if stage == 'delete_save':
                input('Press Enter once the save is deleted on the PS5: ')
                fl.save_deleted()
        fl.send(os.path.dirname(os.path.abspath(path)), path)
        t = _wait(fl, on_stage)
    if t['error']:
        raise SystemExit('error (%s): %s' % (t['code'], t['error']))


def show(path=None):
    path = path or next((lib['zip'] for lib in F.libraries(GAME) if lib['zip']), None)
    if not path:
        raise SystemExit('no decrypted save yet')
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            print('  %-50s %d' % (n, z.getinfo(n).file_size))
        data = z.read(GAME.main + '/memory.dat')
    for c in er_save.characters(data):
        print('slot %d: %s, level %d, %d runes (%d in total), %d min %d s played, version %d%s'
              % (c.slot, c.name, c.level, c.runes, c.runes_total, *divmod(c.seconds, 60), c.version,
                 ' PROBLEMS: ' + ', '.join(c.problems) if c.problems else ''))
        print('   ' + ', '.join('%s %d' % kv for kv in c.attributes.items()))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'download':
        download()
    elif cmd == 'show':
        show(*sys.argv[2:3])
    elif cmd == 'edit' and len(sys.argv) > 3:
        def change(b, slot=int(sys.argv[2])):
            for what, v in (a.split('=', 1) for a in sys.argv[3:]):
                if what == 'runes':
                    b = er_save.with_runes(b, slot, int(v))
                elif what == 'goods':
                    b = er_save.with_goods(b, slot, *(int(x) for x in v.split(':')))
                else:
                    b = er_save.with_attribute(b, slot, what, int(v))
            return b
        edit(change)
    elif cmd == 'send' and len(sys.argv) == 3:
        send(sys.argv[2])
    else:
        raise SystemExit(__doc__)
