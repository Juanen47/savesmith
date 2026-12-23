"""The web server with every game, on made-up folders: routes, shared files, its guards and the single shared task.

    python core/tests/test_webserver.py
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(USERPROFILE=_tmp.name, HOME=_tmp.name, SAVESMITH_DATA=os.path.join(_tmp.name, 'data'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import webserver as W  # noqa: E402


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        W.PAGES.update(W.load_pages())
        W.Handler.log_message = lambda *a: None
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), W.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def ask(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection('127.0.0.1', self.srv.server_port, timeout=10)
        c.request(method, path, body and json.dumps(body), headers)
        r = c.getresponse()
        return r.status, r.read(), r

    def test_pages_and_shared_files(self):
        for path in ('/', '/kcd2/', '/eldenring/', '/kcd2/shared.js', '/eldenring/styles.css', '/i18n/es.json',
                     '/kcd2/i18n/es.json', '/eldenring/i18n/items.es.json', '/api/ping', '/eldenring/api/zips',
                     '/lotf/', '/lotf/app.js', '/lotf/i18n/es.json', '/lotf/api/zips'):
            self.assertEqual(self.ask('GET', path)[0], 200, path)
        self.assertEqual(self.ask('GET', '/eldenring')[2].getheader('Location'), '/eldenring/')

    def test_guards(self):
        for path in ('/nope/', '/../webserver.py', '/kcd2/../../core/flows.py', '/kcd2/..%2ftools/webui.py', '/kcd2/api/nope'):
            self.assertEqual(self.ask('GET', path)[0], 404, path)
        self.assertEqual(self.ask('GET', '/', Host='evil.example')[0], 403)
        self.assertEqual(self.ask('POST', '/eldenring/api/ps5/cancel', {})[0], 403)
        ok = {'X-Savesmith': '1'}
        self.assertEqual(self.ask('POST', '/eldenring/api/ps5/cancel', {}, **ok)[0], 200)
        self.assertEqual(self.ask('POST', '/api/ps5/cancel', {}, **ok)[0], 404)
        self.assertEqual(self.ask('POST', '/eldenring/api/export', {'zip': '../x.zip', 'save': '0'}, **ok)[0], 400)

    def test_one_task_for_both_games(self):
        a, b = W.PAGES['kcd2'].flows, W.PAGES['eldenring'].flows
        go = threading.Event()
        a._start('download', lambda t: go.wait(10))
        try:
            with self.assertRaises(W.F.Busy):
                b._start('discover', lambda t: None)
            self.assertEqual(b.state()['task']['game']['id'], 'kcd2')
            self.assertEqual(b.state()['game']['id'], 'eldenring')
            self.assertIs(a.client, b.client)
        finally:
            go.set()


if __name__ == '__main__':
    unittest.main()
