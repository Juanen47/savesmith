"""KCD2 on PS5 for the shared code in core/ (GarlicSaves, PS5 transfer). Importing this module makes core/ importable."""
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
CORE = os.path.join(REPO, 'core')
if CORE not in sys.path:
    sys.path.insert(0, CORE)

from games import PS5Game  # noqa: E402  (core/games.py)

GAME = PS5Game(
    id='kcd2',
    name='Kingdom Come: Deliverance II',
    titles=('PPSA21704', 'PPSA21705'),
    main='sdimg_playline0',
    backup='sdimg_sce_bu_playline0',
    extras=('sdimg_profiles', 'sdimg_sce_bu_profiles'),
    save_ext='.whs',
)
