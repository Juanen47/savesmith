"""Elden Ring on PS5 for the shared code in core/ (GarlicSaves, PS5 transfer). Importing this module makes core/ importable."""
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
CORE = os.path.join(REPO, 'core')
if CORE not in sys.path:
    sys.path.insert(0, CORE)

from games import PS5Game  # noqa: E402  (core/games.py)

GAME = PS5Game(
    id='eldenring',
    name='Elden Ring',
    titles=('PPSA04609', 'PPSA04610', 'PPSA04608', 'PPSA03169'),    # Europe, America, Asia, Japan
    main='sdimg_sce_sdmemory',
    backup='sdimg_sce_bu_sce_sdmemory',        # both seen in a real European download (22 Dec 2026)
    save_ext='.dat',
)
