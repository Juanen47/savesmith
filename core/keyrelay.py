"""Local key oracle for the PS5 Data Transfer code (vendor/poc), backed by GarlicSaves.

The transfer code connects to oracleHost:oraclePort, sends 32 bytes (the client and server values of the PS5's key
exchange) and expects 40 bytes back (key1 16, key2 16, nonce1 4, nonce2 4). This relay listens on 127.0.0.1 only and
answers each request with a GarlicSaves `ppr_derive` job, as GarlicTransfer's own remote oracle does
(electron/remote_oracle.cjs): POST /api/v1/jobs with client_value and server_value (32 lowercase hex each), poll the
job with its X-Job-Token, and read key1, key2, nonce1, nonce2 (hex) from its JSON result.

The PS5 itself waits only about PS5_KEY_WAIT seconds for a set of keys. Every request is kept as a Derivation (when it
started and ended, and why it failed), so a failed download can tell "GarlicSaves was slow / limited us / refused us"
apart from "the PS5 stopped answering".
"""
import re
import socket
import threading
import time

import garlic_client as G

HEX = re.compile(r'[0-9a-f]+')
SIZES = (('key1', 32), ('key2', 32), ('nonce1', 8), ('nonce2', 8))
PS5_KEY_WAIT = 30           # seconds the PS5 waits for one set of keys
POLL = 3                    # GarlicSaves' fair use: a job is polled at most every 3 s


class Derivation:
    """One key request: started/ended (time.monotonic), reason None (answered) or 'rate_limited', 'refused',
    'failed', 'timeout', 'abandoned' (the transfer code hung up first); retry_after from a 429."""

    def __init__(self):
        self.started = time.monotonic()
        self.ended = None
        self.reason = None
        self.retry_after = None
        self.detail = ''

    @property
    def seconds(self):
        return (self.ended or time.monotonic()) - self.started

    def late(self, limit=PS5_KEY_WAIT):
        """True when the keys didn't reach the transfer code within `limit` seconds."""
        return (self.reason is not None and self.reason != 'rate_limited') or self.seconds > limit

    def limit_left(self):
        """Seconds until a rate limit is over (from its Retry-After), or None."""
        if self.reason != 'rate_limited' or self.retry_after is None:
            return None
        now = time.monotonic()
        return max(0.0, (self.ended or now) + self.retry_after - now)

    def summary(self):
        what = {None: 'answered', 'rate_limited': 'rate limited by GarlicSaves', 'refused': 'refused by GarlicSaves',
                'failed': 'failed at GarlicSaves', 'timeout': 'no answer from GarlicSaves',
                'abandoned': 'the transfer stopped waiting'}[self.reason]
        return 'key request %s after %.0f s%s' % (what, self.seconds, (': ' + self.detail) if self.detail else '')


def derive(client, client_value, server_value, wait=600, log=lambda m: None, gone=lambda: False):
    """The 40 key bytes for one exchange. `gone()` says whether the asker hung up, to stop polling early."""
    body, ctype = G._multipart({'operation': 'ppr_derive', 'client_value': client_value, 'server_value': server_value})
    _, a = client.request('POST', '/api/v1/jobs', body, {'Content-Type': ctype}, timeout=60)
    jid, token = a.get('job_id'), a.get('job_token') or ''
    if not isinstance(jid, str) or not G.ID_RE.fullmatch(jid):
        raise G.GarlicError('GarlicSaves gave no job ID for the key request')
    log('key job %s sent' % jid)
    extra = {'X-Job-Token': token} if token else {}
    deadline = time.monotonic() + wait
    first = True
    while time.monotonic() < deadline:
        if not first:
            time.sleep(POLL)
        first = False
        if gone():
            raise Abandoned('the transfer stopped waiting for these keys')
        _, j = client.request('GET', '/api/v1/jobs/' + jid, headers=extra, timeout=30)
        st = j.get('status')
        if st == 'queued' and j.get('queue_position'):
            log('key job queued: %s of %s' % (j.get('queue_position'), j.get('queue_total')))
        if st == 'done':
            break
        if st == 'failed':
            raise G.GarlicError('key job failed: %s' % (j.get('error') or 'no reason given'))
    else:
        raise TimeoutError('key job timed out')
    _, r = client.request('GET', '/api/v1/jobs/%s/result' % jid, headers=extra, timeout=60)
    out = b''
    for name, n in SIZES:
        v = r.get(name)
        if not isinstance(v, str) or len(v) != n or not HEX.fullmatch(v.lower()):
            raise G.GarlicError('key job result is missing or has a bad %s' % name)
        out += bytes.fromhex(v)
    return out


class Abandoned(Exception):
    pass


def _hung_up(sock):
    """True when the peer closed `sock` (a non-blocking peek reads EOF)."""
    try:
        sock.setblocking(False)
        try:
            return sock.recv(1, socket.MSG_PEEK) == b''
        finally:
            sock.setblocking(True)
    except BlockingIOError:
        return False
    except OSError:
        return True


class KeyRelay:
    def __init__(self, client, log=lambda m: None, wait=600):
        self.client, self.log, self.wait = client, log, wait
        self.requests = self.answered = 0
        self.last_error = None
        self.derivations = []
        self._lock = threading.Lock()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        self._stop = False
        threading.Thread(target=self._loop, daemon=True).start()

    def since(self, t0):
        """The key requests started at or after time.monotonic() t0."""
        with self._lock:
            return [d for d in self.derivations if d.started >= t0]

    def _loop(self):
        while not self._stop:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(c,), daemon=True).start()

    def _handle(self, c):
        with c:
            try:
                c.settimeout(30)
                data = b''
                while len(data) < 32:
                    chunk = c.recv(32 - len(data))
                    if not chunk:
                        return
                    data += chunk
            except OSError:
                return
            d = Derivation()
            with self._lock:
                self.derivations.append(d)
                del self.derivations[:-50]
            self.requests += 1
            try:
                c.settimeout(None)
                keys = derive(self.client, data[:16].hex(), data[16:32].hex(), self.wait, self.log,
                              gone=lambda: _hung_up(c))
                c.sendall(keys)
                self.answered += 1
                self.log('keys sent to the transfer after %.0f s (%d of %d requests answered)'
                         % (d.seconds, self.answered, self.requests))
            except Abandoned as e:
                d.reason, d.detail = 'abandoned', str(e)
            except TimeoutError as e:
                d.reason, d.detail = 'timeout', str(e)
            except G.GarlicError as e:
                d.detail = str(e)
                if e.status == 429:
                    d.reason, d.retry_after = 'rate_limited', e.retry_after
                elif e.status in (401, 403):
                    d.reason = 'refused'
                else:
                    d.reason = 'failed'
            except OSError as e:
                d.reason, d.detail = 'abandoned', str(e)
            finally:
                d.ended = time.monotonic()
                if d.reason:
                    self.last_error = d.summary()
                    self.log(d.summary())

    def close(self):
        self._stop = True
        try:
            self.sock.close()
        except OSError:
            pass
