"""Minimal GarlicSaves client (https://garlicsaves.com/api/docs), standard library only.

Written from the public API docs, the way Save Garage and GarlicTransfer use it:
  * sign-in with GarlicSaves' device authorisation: the user approves a short code on garlicsaves.com; this client never
    sees the account password. It gets a worker key and an installation ID, sent on every request as X-Worker-Key and
    X-Installation-Id.
  * jobs: POST /api/v1/jobs (multipart: operation, files or upload_ids, account_id for encrypt), GET /api/v1/jobs/<id>
    until status is done or failed, GET /api/v1/jobs/<id>/result for the ZIP.
  * files over CHUNK_SIZE go through the chunked upload (POST /api/upload/init, /chunk/<n>, /complete).

Fair use per the docs: 3 installations per account (a new sign-in at the limit revokes the oldest one), 2 active save
jobs and 5 jobs a minute per account. Device code requests: 20 an hour per network.

The worker key is kept in %USERPROFILE%\\.savesmith\\garlic.json (never in the project folder, which syncs), protected with
Windows DPAPI when available.
"""
import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid

SERVER = 'https://garlicsaves.com'
USER_AGENT = 'Savesmith/0.1 (personal save editor)'
DEVICE_NAME = 'Savesmith'
CHUNK_SIZE = 10 * 1024 * 1024
STATE_DIR = os.path.join(os.path.expanduser('~'), '.savesmith')
_OLD_STATE_DIR = os.path.join(os.path.expanduser('~'), '.forja')     # Savesmith's name up to 0.1.0
STATE_FILE = os.path.join(STATE_DIR, 'garlic.json')
if not os.path.exists(STATE_DIR) and os.path.isdir(_OLD_STATE_DIR):
    try:
        os.rename(_OLD_STATE_DIR, STATE_DIR)
    except OSError:
        STATE_DIR, STATE_FILE = _OLD_STATE_DIR, os.path.join(_OLD_STATE_DIR, 'garlic.json')
TOKEN_RE = re.compile(r'[!#-\[\]-~]{16,512}')
ID_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}')
POLL_EVERY = 4
JOB_TIMEOUT = 60 * 60


class GarlicError(Exception):
    def __init__(self, msg, status=None, retry_after=None):
        super().__init__(msg)
        self.status, self.retry_after = status, retry_after


class NotSignedIn(GarlicError):
    pass


# ---- local key storage (DPAPI on Windows)
def _dpapi(data, protect):
    if os.name != 'nt':
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class Blob(ctypes.Structure):
            _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]
        buf = ctypes.create_string_buffer(data, len(data))
        inp, out = Blob(len(data), buf), Blob()
        fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
        if not fn(ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out)):
            return None
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(out.pbData)
    except Exception:
        return None


def load_credentials():
    try:
        with open(STATE_FILE, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    key = d.get('worker_key')
    if d.get('protected'):
        raw = _dpapi(base64.b64decode(key or ''), False)
        key = raw.decode('ascii') if raw else None
    if not key or not TOKEN_RE.fullmatch(key):
        return None
    return {'worker_key': key, 'installation_id': d.get('installation_id'), 'username': d.get('username')}


def save_credentials(cred):
    os.makedirs(STATE_DIR, exist_ok=True)
    sealed = _dpapi(cred['worker_key'].encode('ascii'), True)
    d = {'username': cred.get('username'), 'installation_id': cred.get('installation_id')}
    if sealed:
        d.update(worker_key=base64.b64encode(sealed).decode('ascii'), protected=True)
    else:
        d.update(worker_key=cred['worker_key'], protected=False)
    tmp = STATE_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8', opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        json.dump(d, f)
    os.replace(tmp, STATE_FILE)
    try:
        os.chmod(STATE_FILE, 0o600)
    except OSError:
        pass


def forget_credentials():
    try:
        os.remove(STATE_FILE)
    except OSError:
        pass


# ---- HTTP
class Client:
    def __init__(self, server=SERVER, credentials=None, opener=None):
        self.server = server.rstrip('/')
        self.cred = credentials if credentials is not None else load_credentials()
        self.opener = opener or urllib.request.build_opener(_NoRedirect)

    @property
    def signed_in(self):
        return bool(self.cred)

    def _headers(self, auth=True, extra=None):
        h = {'User-Agent': USER_AGENT, 'X-Client': USER_AGENT, 'Accept': 'application/json'}
        if auth:
            if not self.cred:
                raise NotSignedIn('not signed in to GarlicSaves')
            h['X-Worker-Key'] = self.cred['worker_key']
            if self.cred.get('installation_id'):
                h['X-Installation-Id'] = str(self.cred['installation_id'])
        h.update(extra or {})
        return h

    def request(self, method, path, body=None, headers=None, auth=True, timeout=120, raw=False, out_file=None):
        req = urllib.request.Request(self.server + path, data=body, method=method, headers=self._headers(auth, headers))
        try:
            resp = self.opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            status, data, hdrs = e.code, e.read(), e.headers
        except (urllib.error.URLError, OSError) as e:
            raise GarlicError('no answer from GarlicSaves (%s)' % getattr(e, 'reason', e)) from None
        else:
            status, hdrs = resp.status, resp.headers
            if out_file and 200 <= status < 300:
                with open(out_file, 'wb') as f:
                    while True:
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                return status, None
            data = resp.read()
        if raw:
            return status, data
        try:
            ans = json.loads(data or b'{}')
        except ValueError:
            ans = None
        if status in (401, 403) and auth:
            raise GarlicError('GarlicSaves refused the key (%d): %s' % (status, _err(ans)), status)
        if status == 429:
            ra = hdrs.get('Retry-After') if hdrs else None
            raise GarlicError('GarlicSaves asks to wait (rate limit)', 429, int(ra) if ra and ra.isdigit() else None)
        if status in (301, 302, 303, 307, 308):
            raise GarlicError('GarlicSaves answered with a redirect; not followed', status)
        if not 200 <= status < 300 and status != 202:
            raise GarlicError('GarlicSaves error %d: %s' % (status, _err(ans)), status)
        return status, ans if isinstance(ans, dict) else {}

    def alive(self, timeout=15):
        """True when the GarlicSaves API answers anything but a server error. The website can be up while it hangs."""
        try:
            self.request('GET', '/api/v1/status', timeout=timeout)
        except GarlicError as e:
            return e.status is not None and e.status < 500
        return True

    # ---- sign-in (device authorisation)
    def start_sign_in(self):
        _, a = self.request('POST', '/api/v1/device/code', json.dumps({'name': DEVICE_NAME}).encode(),
                            {'Content-Type': 'application/json'}, auth=False, timeout=40)
        link = a.get('verification_uri') or ''
        if not (isinstance(a.get('device_code'), str) and isinstance(a.get('user_code'), str)
                and link.startswith('https://')):
            raise GarlicError('unexpected sign-in answer')
        return {'device_code': a['device_code'], 'user_code': a['user_code'], 'verification_uri': link,
                'expires_in': int(a.get('expires_in') or 600), 'interval': max(3, int(a.get('interval') or 3))}

    def check_sign_in(self, device_code):
        """'pending', 'slow_down', or the credentials dict (saved). Raises GarlicError when refused or expired."""
        try:
            status, a = self.request('POST', '/api/v1/device/token', json.dumps({'device_code': device_code}).encode(),
                                     {'Content-Type': 'application/json'}, auth=False, timeout=40)
        except GarlicError as e:
            if e.status == 429:
                return 'slow_down'
            if e.status in (403, 404, 410):
                raise GarlicError({403: 'sign-in refused', 404: 'code not found', 410: 'code expired'}[e.status], e.status)
            raise
        if status == 202 or a.get('status') in ('authorization_pending', 'pending'):
            return 'pending'
        key, inst = a.get('worker_key'), a.get('installation_id')
        if isinstance(inst, int):
            inst = str(inst)
        if a.get('status') != 'authorized' or not isinstance(key, str) or not TOKEN_RE.fullmatch(key) \
                or not isinstance(inst, str) or not ID_RE.fullmatch(inst):
            raise GarlicError('unexpected sign-in answer')
        self.cred = {'worker_key': key, 'installation_id': inst, 'username': str(a.get('username') or '')[:64]}
        save_credentials(self.cred)
        return self.cred

    def sign_out(self):
        self.cred = None
        forget_credentials()

    # ---- uploads and jobs
    def _upload(self, path, filename, on_progress=None):
        size = os.path.getsize(path)
        _, a = self.request('POST', '/api/upload/init',
                            json.dumps({'filename': filename, 'total_size': size, 'chunk_size': CHUNK_SIZE}).encode(),
                            {'Content-Type': 'application/json'})
        up = a.get('upload_id')
        if not isinstance(up, str) or not ID_RE.fullmatch(up):
            raise GarlicError('no upload ID')
        sent = 0
        with open(path, 'rb') as f:
            n = 0
            while True:
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break
                for attempt in range(4):
                    try:
                        self.request('POST', '/api/upload/%s/chunk/%d' % (up, n), chunk,
                                     {'Content-Type': 'application/octet-stream'}, timeout=300)
                        break
                    except GarlicError as e:
                        if attempt == 3 or (e.status and e.status < 500 and e.status != 429):
                            raise
                        time.sleep(e.retry_after or 5 * (attempt + 1))
                sent += len(chunk)
                n += 1
                if on_progress:
                    on_progress({'stage': 'uploading', 'sent': sent, 'size': size})
        self.request('POST', '/api/upload/%s/complete' % up)
        return up

    def submit(self, operation, path, filename, fields=None, on_progress=None):
        fields = dict(fields or {}, operation=operation)
        files = None
        if os.path.getsize(path) > CHUNK_SIZE:
            fields['upload_ids'] = json.dumps([self._upload(path, filename, on_progress)])
        else:
            with open(path, 'rb') as f:
                files = (filename, f.read())
        body, ctype = _multipart(fields, files)
        for attempt in range(6):
            try:
                _, a = self.request('POST', '/api/v1/jobs', body, {'Content-Type': ctype}, timeout=600)
                break
            except GarlicError as e:
                if e.status == 429 and attempt < 5:      # 2 active jobs / 5 a minute: wait and send again
                    if on_progress:
                        on_progress({'stage': 'rate_limited', 'wait': e.retry_after or 30})
                    time.sleep(min(e.retry_after or 30, 120))
                    continue
                raise
        jid = a.get('job_id')
        if not isinstance(jid, str) or not ID_RE.fullmatch(jid):
            raise GarlicError('GarlicSaves gave no job ID: %s' % _err(a))
        return jid

    def wait(self, job_id, on_progress=None, timeout=JOB_TIMEOUT):
        t0 = time.monotonic()
        misses = 0
        while time.monotonic() - t0 < timeout:
            try:
                _, j = self.request('GET', '/api/v1/jobs/' + job_id, timeout=60)
                misses = 0
            except GarlicError as e:
                misses += 1
                if misses >= 5 or (e.status and e.status < 500 and e.status != 429):
                    raise
                time.sleep(e.retry_after or 10)
                continue
            st = j.get('status')
            if on_progress:
                on_progress({'stage': st or 'queued', 'job': job_id, 'position': j.get('queue_position') or j.get('position'),
                             'waited': int(time.monotonic() - t0)})
            if st == 'done':
                return j
            if st == 'failed':
                raise GarlicError('GarlicSaves job failed: %s' % (j.get('error') or 'no reason given'))
            time.sleep(POLL_EVERY)
        raise GarlicError('the GarlicSaves job took longer than %d minutes' % (timeout // 60))

    def result(self, job_id, out_path):
        for attempt in range(4):
            try:
                self.request('GET', '/api/v1/jobs/%s/result' % job_id, timeout=900, out_file=out_path)
                return out_path
            except GarlicError as e:
                if attempt == 3:
                    raise
                time.sleep(e.retry_after or 10)

    def run(self, operation, path, filename, out_path, fields=None, on_progress=None):
        jid = self.submit(operation, path, filename, fields, on_progress)
        self.wait(jid, on_progress)
        if on_progress:
            on_progress({'stage': 'downloading', 'job': jid})
        return self.result(jid, out_path)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _err(ans):
    if isinstance(ans, dict):
        return str(ans.get('error') or ans.get('message') or ans.get('code') or '')[:200]
    return ''


def _multipart(fields, file=None):
    b = '----savesmith' + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (b, k, v)).encode('utf-8'))
    if file:
        name, data = file
        parts.append(('--%s\r\nContent-Disposition: form-data; name="files"; filename="%s"\r\n'
                      'Content-Type: application/octet-stream\r\n\r\n' % (b, name)).encode('utf-8') + data + b'\r\n')
    parts.append(('--%s--\r\n' % b).encode())
    return b''.join(parts), 'multipart/form-data; boundary=' + b
