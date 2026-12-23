"""Lords of the Fallen (2023) on PS5 for the shared code in core/. Importing this module makes core/ importable."""
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
CORE = os.path.join(REPO, 'core')
if CORE not in sys.path:
    sys.path.insert(0, CORE)

from games import PS5Game  # noqa: E402  (core/games.py)

GAME = PS5Game(
    id='lotf',
    name='Lords of the Fallen',
    titles=('PPSA03641', 'PPSA07064'),          # Europe (seen in a real download, 22 Dec 2026), America (PlayStation Store)
    main='sdimg_Save00',
    each=r'sdimg_Save\d\d(b\d)?',               # each character is saved in turns: Save00, Save00b1, Save00b2
    save_ext='.sav',
)
