"""Where Savesmith keeps its data: a Savesmith folder inside the user's documents folder."""
import os
import re
import sys


def documents():
    """~/Documents, or on Linux the documents folder the desktop uses (~/Documentos on a Spanish one)."""
    home = os.path.expanduser('~')
    default = os.path.join(home, 'Documents')
    if not sys.platform.startswith('linux'):
        return default
    config = os.environ.get('XDG_CONFIG_HOME') or os.path.join(home, '.config')
    try:
        with open(os.path.join(config, 'user-dirs.dirs'), encoding='utf-8') as f:
            m = re.search(r'^\s*XDG_DOCUMENTS_DIR="(.+)"', f.read(), re.M)
    except (OSError, ValueError):
        return default
    if not m:
        return default
    d = os.path.normpath(re.sub(r'^\$HOME(?=/|$)', lambda _: home, m.group(1)))
    # the home folder itself is how xdg-user-dirs says that there is no documents folder
    return d if os.path.isabs(d) and d != os.path.normpath(home) else default


def data_dir():
    """The data folder. SAVESMITH_DATA overrides it. An earlier folder is moved there once if there is no new one yet:
    Forja (Savesmith's name up to 0.1.0) or, on Linux, the one in ~/Documents. If the move fails (a file is open), the
    earlier folder is used as it is, so nothing is lost."""
    if os.environ.get('SAVESMITH_DATA'):
        return os.environ['SAVESMITH_DATA']
    docs = documents()
    new = os.path.join(docs, 'Savesmith')
    if os.path.exists(new):
        return new
    for old in (os.path.join(docs, 'Forja'), os.path.join(os.path.expanduser('~'), 'Documents', 'Savesmith')):
        if old != new and os.path.isdir(old):
            try:
                os.makedirs(docs, exist_ok=True)
                os.rename(old, new)
            except OSError:
                return old
            break
    return new
