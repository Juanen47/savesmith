"""Write an edited copy of a decrypted Elden Ring zip: shared by the command line (er.py) and the page (er_web.py)."""
import datetime as dt
import os
import zipfile

from er_ps5 import GAME
import ps5crypt as C


def read(path):
    with zipfile.ZipFile(path) as z:
        return z.read(GAME.main + '/memory.dat')


def write_copy(src, change):
    """A new zip next to `src`, with change(memory.dat) in the main image and in the PS5's backup. Returns its path."""
    out = os.path.join(os.path.dirname(os.path.abspath(src)),
                       'edited-memory-%s_dec.zip' % dt.datetime.now().strftime('%Y%m%d-%H%M%S'))
    try:
        with zipfile.ZipFile(src) as z, zipfile.ZipFile(out + '.part', 'w', zipfile.ZIP_STORED) as w:
            names = [n for n in z.namelist() if n.startswith(GAME.main + '/')]
            edited = change(z.read(GAME.main + '/memory.dat'))
            for folder in GAME.folders:
                for n in names:
                    rel = n.split('/', 1)[1]
                    data = edited if rel == 'memory.dat' else z.read(n)
                    if rel == 'chives.json':
                        data = C._chives(data, folder)
                    w.writestr('%s/%s' % (folder, rel), data)
        os.replace(out + '.part', out)
    finally:
        if os.path.exists(out + '.part'):
            os.remove(out + '.part')
    return out
