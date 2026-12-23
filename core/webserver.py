"""Savesmith's local web server: the page to choose a game at /, and each game's page and JSON API at /<game>/.

    python core/webserver.py [--port 8765] [--no-browser]

It listens on 127.0.0.1 only. Requests must come from the page itself: the Host header must be the local address, and
every POST needs the X-Savesmith header (a page on another site can't send it without a CORS preflight, which this
server never answers). Files come from the game's ui folder, then from core/ui, which every game shares.
"""
import argparse
import importlib
import json
import os
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
UI = os.path.join(HERE, 'ui')
sys.path.insert(0, HERE)
import flows as F  # noqa: E402

GAMES = (('kcd2', 'webui'), ('eldenring', 'er_web'), ('lotf', 'lotf_web'))        # games/<id>/tools/<module>.py, which defines PAGE
TYPES = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
         '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png',
         '.json': 'application/json; charset=utf-8'}


def load_pages():
    """{id: Page}. The games share one GarlicSaves sign-in, one console and one running task: there is one PS5."""
    pages, first = {}, None
    for gid, module in GAMES:
        sys.path.insert(0, os.path.join(REPO, 'games', gid, 'tools'))
        page = importlib.import_module(module).PAGE
        flows = F.Flows(page.game, first)
        first = first or flows
        page.connect(flows)
        pages[gid] = page
    return pages


PAGES = {}


def _file(name, *folders):
    for d in folders:
        p = os.path.abspath(os.path.join(d, name))
        if p.startswith(d + os.sep) and os.path.isfile(p):
            return p
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = 'savesmith'

    def log_message(self, fmt, *args):
        sys.stderr.write('[web] %s\n' % (fmt % args))

    def _host_ok(self):
        host = (self.headers.get('Host') or '').split(':')[0]
        return host in ('127.0.0.1', 'localhost')

    def _send(self, code, body, ctype='application/json; charset=utf-8', location=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        if location:
            self.send_header('Location', location)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(data)

    def _route(self):
        """(page or None, path inside it, query)."""
        u = urllib.parse.urlparse(self.path)
        gid, slash, rest = u.path.lstrip('/').partition('/')
        page = PAGES.get(gid)
        if page and not slash:
            return page, None, {}
        return page, '/' + rest if page else u.path, dict(urllib.parse.parse_qsl(u.query))

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {'error': 'forbidden'})
        page, path, q = self._route()
        if path is None:                        # /kcd2 -> /kcd2/, so the page's relative links work
            return self._send(302, b'', 'text/plain', '/%s/' % page.game.id)
        if not page and path == '/api/ping':
            return self._send(200, {'savesmith': True})
        if page and path in page.gets:
            try:
                return self._send(200, page.gets[path](q))
            except (LookupError, ValueError, SystemExit) as e:
                return self._send(400, {'error': str(e)})
        p = _file(path.lstrip('/') or 'index.html', *([page.ui, UI] if page else [UI]))
        if not p:
            return self._send(404, {'error': 'not found'})
        with open(p, 'rb') as f:
            return self._send(200, f.read(), TYPES.get(os.path.splitext(p)[1], 'application/octet-stream'))

    def do_POST(self):
        if not self._host_ok() or self.headers.get('X-Savesmith') != '1':
            return self._send(403, {'error': 'forbidden'})
        n = int(self.headers.get('Content-Length') or 0)
        if n > 1_000_000:
            return self._send(413, {'error': 'too large'})
        page, path, _ = self._route()
        if not page or path not in page.posts:
            return self._send(404, {'error': 'not found'})
        try:
            return self._send(200, page.posts[path](json.loads(self.rfile.read(n) or b'{}')))
        except F.Busy as e:
            return self._send(409, {'error': str(e)})
        except (LookupError, ValueError, TypeError, SystemExit, RuntimeError, OSError) as e:
            return self._send(400, {'error': str(e)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true')
    a = ap.parse_args()
    PAGES.update(load_pages())
    srv = ThreadingHTTPServer(('127.0.0.1', a.port), Handler)
    url = 'http://127.0.0.1:%d/' % a.port
    print('Savesmith at', url, '(Ctrl+C to stop)')
    if not a.no_browser:
        threading.Timer(0.5, webbrowser.open, (url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
