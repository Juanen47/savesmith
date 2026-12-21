"""Savesmith's launcher: starts the editor's local server and opens it in the browser.

The installer runs it with the bundled pythonw.exe (no console window). If Savesmith is already running, it only opens
the browser. Output goes to ~/Documents/Savesmith/logs/savesmith.log, since pythonw has no console.
"""
import os
import sys
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
URL = 'http://127.0.0.1:%d/' % PORT
DOCS = os.path.join(os.path.expanduser('~'), 'Documents')


def data_dir():
    """Documents\\Savesmith, moving Documents\\Forja there first (Savesmith's name up to 0.1.0)."""
    if os.environ.get('SAVESMITH_DATA'):
        return os.environ['SAVESMITH_DATA']
    new, old = os.path.join(DOCS, 'Savesmith'), os.path.join(DOCS, 'Forja')
    if not os.path.exists(new) and os.path.isdir(old):
        try:
            os.rename(old, new)
        except OSError:
            return old
    return new


def running():
    try:
        with urllib.request.urlopen(URL + 'api/zips', timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def main():
    if running():
        webbrowser.open(URL)
        return
    logs = os.path.join(data_dir(), 'logs')
    os.makedirs(logs, exist_ok=True)
    if sys.stdout is None or sys.executable.lower().endswith('pythonw.exe'):
        log = open(os.path.join(logs, 'savesmith.log'), 'a', encoding='utf-8', buffering=1)
        sys.stdout = sys.stderr = log
    sys.path.insert(0, os.path.join(HERE, 'games', 'kcd2', 'tools'))
    import webui
    sys.argv = [sys.argv[0], '--port', str(PORT)]
    webui.main()


if __name__ == '__main__':
    main()
