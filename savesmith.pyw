"""Savesmith's launcher: starts the editor's local server and opens it in the browser.

The Windows installer runs it with the bundled pythonw.exe (no console window), and the Linux package's menu entry with
--log. If Savesmith is already running, it only opens the browser. Without a console, output goes to logs/savesmith.log in
Savesmith's data folder (core/paths.py).
"""
import os
import sys
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
URL = 'http://127.0.0.1:%d/' % PORT
sys.path.insert(0, os.path.join(HERE, 'core'))
import paths  # noqa: E402  (core/paths.py)


def running():
    try:
        with urllib.request.urlopen(URL + 'api/ping', timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def main():
    if running():
        webbrowser.open(URL)
        return
    logs = os.path.join(paths.data_dir(), 'logs')
    os.makedirs(logs, exist_ok=True)
    if '--log' in sys.argv[1:] or sys.stdout is None or sys.executable.lower().endswith('pythonw.exe'):
        log = open(os.path.join(logs, 'savesmith.log'), 'a', encoding='utf-8', buffering=1)
        sys.stdout = sys.stderr = log
    import webserver
    sys.argv = [sys.argv[0], '--port', str(PORT)]
    webserver.main()


if __name__ == '__main__':
    main()
