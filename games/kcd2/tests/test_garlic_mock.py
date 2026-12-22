"""End-to-end check of garlic_client + ps5crypt against a fake GarlicSaves on 127.0.0.1 (no real service is used).

    python -I tests/test_garlic_mock.py

The fake server implements the documented endpoints: device code/token (pending once, then authorized), chunked
uploads, multipart jobs, job status (queued -> running -> done) and results. "decrypt" answers with the decrypted
folder from saves/original; "encrypt" answers with a fake image of the size chives.json declares.
"""
import io
import json
import time
import os
import re
import sys
import tempfile
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from kcd2_ps5 import GAME  # noqa: E402  (also puts core/ on the path)
import garlic_client as G  # noqa: E402
import ps5crypt as P  # noqa: E402

KEY = 'k' * 40
DEC_SRC = os.path.join(ROOT, 'saves', 'original', 'sdimg_playline0')
state = {'polls': 0, 'uploads': {}, 'jobs': {}, 'seen_headers': set()}


def fake_decrypt_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as z:
        for d, ds, fs in os.walk(DEC_SRC):
            for f in fs:
                p = os.path.join(d, f)
                rel = os.path.relpath(p, DEC_SRC).replace('\\', '/')
                if rel.endswith('.whs') and not rel.startswith(('save396', 'exit')):
                    continue                    # keep the test quick: two saves are enough
                z.write(p, 'sdimg_playline0/' + rel)
    return buf.getvalue()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _auth(self):
        state['seen_headers'].add((self.headers.get('X-Worker-Key') == KEY, self.headers.get('X-Installation-Id')))
        if self.headers.get('X-Worker-Key') != KEY:
            self._json(401, {'error': 'bad key'})
            return False
        return True

    def _body(self):
        return self.rfile.read(int(self.headers.get('Content-Length') or 0))

    def do_POST(self):
        p = self.path
        if p == '/api/v1/device/code':
            return self._json(200, {'device_code': 'dc-123', 'user_code': 'ABCD-1234',
                                    'verification_uri': 'https://garlicsaves.com/device', 'expires_in': 600, 'interval': 0})
        if p == '/api/v1/device/token':
            state['polls'] += 1
            if state['polls'] == 1:
                return self._json(202, {'status': 'authorization_pending'})
            return self._json(200, {'status': 'authorized', 'worker_key': KEY, 'installation_id': 'inst-1', 'username': 'tester'})
        if not self._auth():
            return
        body = self._body()
        if p == '/api/upload/init':
            up = 'up%d' % len(state['uploads'])
            state['uploads'][up] = {}
            return self._json(200, {'upload_id': up})
        m = re.fullmatch(r'/api/upload/(\w+)/chunk/(\d+)', p)
        if m:
            state['uploads'][m[1]][int(m[2])] = body
            return self._json(200, {'ok': True})
        m = re.fullmatch(r'/api/upload/(\w+)/complete', p)
        if m:
            return self._json(200, {'ok': True})
        if p == '/api/v1/jobs':
            text = body.decode('latin-1')
            fields = dict(re.findall(r'name="(\w+)"\r\n\r\n([^\r]*)\r\n', text))
            op = fields.get('operation')
            if op == 'ppr_derive':
                cv, sv = fields.get('client_value', ''), fields.get('server_value', '')
                assert re.fullmatch(r'[0-9a-f]{32}', cv) and re.fullmatch(r'[0-9a-f]{32}', sv), fields
                jid = 'ppr%d' % len(state['jobs'])
                state['jobs'][jid] = {'n': 0, 'op': op, 'token': 'tok', 'result': json.dumps(
                    {'key1': cv, 'key2': sv, 'nonce1': '01020304', 'nonce2': '05060708'}).encode()}
                return self._json(201, {'job_id': jid, 'status': 'queued', 'job_token': 'tok'})
            if op == 'decrypt':
                assert fields.get('upload_ids') or 'filename=' in text
                result = fake_decrypt_zip()
            elif op == 'encrypt':
                assert re.fullmatch(r'[0-9a-f]{16}', fields.get('account_id', '')), fields
                wz = zipfile.ZipFile(io.BytesIO(body[body.index(b'PK\x03\x04'):body.rindex(b'\r\n--')]))
                folder = wz.namelist()[0].split('/')[0]
                size = json.loads(wz.read(folder + '/chives.json'))['original_image_size_bytes']
                img = io.BytesIO()
                with zipfile.ZipFile(img, 'w') as z:
                    z.writestr(folder, b'\x01' * 0x2000 + b'\0' * 0)
                state['enc_size'] = size
                result = img.getvalue()
            else:
                return self._json(400, {'error': 'bad operation'})
            jid = 'job%d' % len(state['jobs'])
            state['jobs'][jid] = {'n': 0, 'result': result, 'op': op}
            return self._json(201, {'job_id': jid, 'status': 'queued'})
        self._json(404, {'error': 'nope'})

    def do_GET(self):
        if not self._auth():
            return
        m = re.fullmatch(r'/api/v1/jobs/(\w+)(/result)?', self.path)
        if not m or m[1] not in state['jobs']:
            return self._json(404, {'error': 'nope'})
        j = state['jobs'][m[1]]
        if j.get('token') and self.headers.get('X-Job-Token') != j['token']:
            return self._json(403, {'error': 'bad job token'})
        if m[2]:
            data = j['result']
            self.send_response(200)
            self.send_header('Content-Type', 'application/zip')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        j['n'] += 1
        return self._json(200, {'job_id': m[1], 'status': ['queued', 'running', 'done'][min(j['n'] - 1, 2)]})


def main():
    srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = 'http://127.0.0.1:%d' % srv.server_address[1]
    G.POLL_EVERY = 0
    with tempfile.TemporaryDirectory() as tmp:
        G.STATE_DIR = tmp
        G.STATE_FILE = os.path.join(tmp, 'garlic.json')
        c = G.Client(base, credentials={})
        c.cred = None
        code = c.start_sign_in()
        assert code['user_code'] == 'ABCD-1234'
        assert c.check_sign_in(code['device_code']) == 'pending'
        cred = c.check_sign_in(code['device_code'])
        assert cred['username'] == 'tester'
        stored = G.load_credentials()
        assert stored and stored['worker_key'] == KEY, 'credentials not stored'
        raw = open(G.STATE_FILE).read()
        assert KEY not in raw or os.name != 'nt', 'key stored in clear text on Windows'

        # a fake GarlicTransfer download: images bigger than one chunk so the chunked upload runs
        dl = os.path.join(tmp, 'Saves', 'user', 'PPSA21704')
        os.makedirs(dl)
        for n in GAME.folders + GAME.extras:
            with open(os.path.join(dl, n), 'wb') as f:
                f.write(os.urandom(256) * (G.CHUNK_SIZE // 256 + 3))
        found = P.downloads(GAME, tmp)
        assert len(found) == 1 and found[0]['title'] == 'PPSA21704'

        events = []
        dec = os.path.join(tmp, 'dec.zip')
        P.decrypt_download(c, GAME, dl, dec, events.append)
        assert any(e.get('stage') == 'uploading' for e in events), 'no chunked upload'
        with zipfile.ZipFile(dec) as z:
            names = z.namelist()
            assert GAME.main + '/save396.whs' in names and GAME.backup + '/save396.whs' in names
            assert json.loads(z.read(GAME.backup + '/chives.json'))['encrypted_name'] == GAME.backup
            assert z.read(GAME.main + '/save396.whs') == z.read(GAME.backup + '/save396.whs')

        # the editor works on it
        import kcd2edit as E
        edited = os.path.join(tmp, 'edited.zip')
        E.apply_changes(dec, edited, 'save396', {'groschen': 1234})

        # encrypt: the fake returns 0x2000 bytes, so the size check must refuse it...
        try:
            P.encrypt_zip(c, GAME, edited, dl, os.path.join(tmp, 'enc.zip'))
            raise AssertionError('size check did not fire')
        except G.GarlicError as e:
            assert 'expected size' in str(e)
        # ...and pass once the declared size matches what comes back
        with zipfile.ZipFile(edited) as z, zipfile.ZipFile(os.path.join(tmp, 'edited2.zip'), 'w') as o:
            for i in z.infolist():
                data = z.read(i)
                if i.filename.endswith('chives.json'):
                    d = json.loads(data); d['original_image_size_bytes'] = 0x2000; data = json.dumps(d).encode()
                o.writestr(i, data)
        enc = P.encrypt_zip(c, GAME, os.path.join(tmp, 'edited2.zip'), dl, os.path.join(tmp, 'enc.zip'))
        with zipfile.ZipFile(enc) as z:
            assert sorted(z.namelist()) == sorted(GAME.folders + GAME.extras), z.namelist()
            assert z.getinfo(GAME.extras[0]).file_size == os.path.getsize(os.path.join(dl, GAME.extras[0]))
        assert all(ok for ok, _ in state['seen_headers']) and ('inst-1' in {i for _, i in state['seen_headers']})
        # key relay: 32 bytes in, 40 bytes out through a ppr_derive job
        import socket
        import keyrelay
        relay = keyrelay.KeyRelay(c)
        with socket.create_connection(('127.0.0.1', relay.port), timeout=30) as s:
            s.sendall(bytes(range(32)))
            got = b''
            while len(got) < 40:
                chunk = s.recv(64)
                if not chunk:
                    break
                got += chunk
        assert got == bytes(range(32)) + bytes([1, 2, 3, 4, 5, 6, 7, 8]), got.hex()
        for _ in range(50):                     # the relay records the answered request
            if relay.derivations and relay.derivations[-1].ended:
                break
            time.sleep(0.1)
        assert [d.reason for d in relay.derivations] == [None] and not relay.derivations[0].late()
        relay.close()
        check_download_errors()
        c.sign_out()
        assert G.load_credentials() is None
    srv.shutdown()
    print('OK: key relay, sign-in, key storage, chunked upload, decrypt, edit, encrypt, size check, output zip')


def check_download_errors():
    """flows.download_error names a failed download as Save Garage's cases do."""
    import keyrelay
    from flows import download_error as E, send_error

    def deriv(reason=None, seconds=1):
        d = keyrelay.Derivation(); d.started -= seconds; d.ended = d.started + seconds; d.reason = reason
        return d
    eof = 'RuntimeError: EOFError: connection closed after 0/24 bytes'
    assert E(eof, 'power', [deriv()]) == 'power_closed'
    assert E('TimeoutError: timed out', 'power', [deriv()]) == 'power_timeout'
    assert E('TimeoutError: timed out', 'connecting', [deriv(seconds=45)]) == 'key_timeout'
    assert E('TimeoutError: timed out', 'connecting', [deriv()]) == 'console_timeout'
    assert E(eof, 'connecting', [deriv('abandoned')]) == 'key_timeout'
    assert E(eof, 'connecting', [deriv('rate_limited')]) == 'key_rate_limited'
    assert E(eof, 'connecting', [deriv('refused')]) == 'key_refused'
    assert E('client rejected Data Transfer with result 0x12. The saved pairing was not accepted', 'power', []) == 'power_timeout'
    assert [send_error(x) for x in ([], [deriv()], [deriv('timeout')], [deriv('rate_limited')], [deriv('refused')])] == \
        [None, None, 'garlic_down', 'key_rate_limited', 'key_refused']
    assert E('client rejected Data Transfer with result 0x11.', 'power', []) == 'console_rejected'
    assert E('the PS5 refused the saved pairing: pair it again', 'connecting', []) == 'pairing_rejected'
    assert E('boom', 'downloading', []) == 'download_failed'


if __name__ == '__main__':
    main()
