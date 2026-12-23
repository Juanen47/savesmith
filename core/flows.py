"""Long-running flows behind the web UI: GarlicSaves sign-in, PS5 discovery and pairing, download + decrypt, and
encrypt + send-back. One task runs at a time; its state (stage, message, progress, log, result or error) is polled
by the page through webserver.py.
"""
import datetime as dt
import json
import os
import shutil
import threading
import time
import traceback
import zipfile
from pathlib import Path

import garlic_client as G
import keyrelay
import ps5crypt as C
import ps5link as L

LOG_MAX = 400
KEY_RETRY_WAIT = 5          # seconds before the one automatic retry when GarlicSaves was too slow with the keys
LIMIT_WAIT, LIMIT_MAX = 60, 75   # a rate-limited key request: wait its Retry-After (60 s if none), at most 75 s
DOWNLOAD_ROOM = 2 << 30     # free bytes a download needs: the PS5's files, the decrypted zip and the backup



META = 'savesmith.json'          # a download's metadata; 'forja.json' in downloads made before the rename (0.1.0)


def meta_file(lib):
    lib = Path(lib)
    return lib / META if (lib / META).exists() or not (lib / 'forja.json').exists() else lib / 'forja.json'

def _images(lib, meta):
    """The folder of a download's images, from where the download is now: its stored path is wrong once it has moved."""
    return L.images_dir(lib, meta['owner'], meta['title'])


class Busy(Exception):
    pass


class Failure(Exception):
    """A failure the page explains with its own steps: `code` names it (see ui ERRORS), the message is the detail."""

    def __init__(self, code, detail=''):
        super().__init__(detail or code)
        self.code = code


def download_error(err, stage, tried):
    """The code for a failed download attempt, from the transfer code's error, the last stage it reached and the key
    requests made meanwhile (keyrelay.Derivation).

    A key request GarlicSaves refused or limited decides it: without those keys nothing else could work. The PS5
    closing its connection while it waits for its power button means it went into rest mode or turned off (the button
    held too long): power_closed, and no automatic retry can reach it. A timeout at the power step is the button's;
    any other timeout is GarlicSaves' when a key request of this attempt came too late, otherwise the PS5's."""
    for d in tried:
        if d.reason == 'refused':
            return 'key_refused'
        if d.reason == 'rate_limited':
            return 'key_rate_limited'
    m = (err or '').lower()
    if 'refused the saved pairing' in m:
        return 'pairing_rejected'
    if 'identity changed' in m:
        return 'console_changed'
    if stage == 'power' and 'result 0x12.' in m:        # the PS5's own wait for the button ran out
        return 'power_timeout'
    if 'rejected' in m:
        return 'console_rejected'
    closed = m.startswith(('eoferror', 'connectionreseterror', 'connectionabortederror', 'brokenpipeerror')) \
        or 'connection closed' in m
    if stage == 'power' and closed:
        return 'power_closed'
    if 'timed out' not in m and 'timeout' not in m:
        return 'key_timeout' if closed and any(d.late() for d in tried) else 'download_failed'
    if stage == 'power':
        return 'power_timeout'
    return 'key_timeout' if any(d.late() for d in tried) else 'console_timeout'


def send_error(tried):
    """The code for a send-back that failed because its last key request did, or None. The PS5 only closes the
    connection then, so without this the console would get the blame."""
    if not tried or not tried[-1].late() and tried[-1].reason != 'rate_limited':
        return None
    return {'refused': 'key_refused', 'rate_limited': 'key_rate_limited'}.get(tried[-1].reason, 'garlic_down')


class Flows:
    """The flows of one game. `share`: another game's Flows whose sign-in, console and task this one uses too, so two
    pages never talk to the PS5 at once."""

    def __init__(self, game, share=None):
        self.game = game                # games.PS5Game of the editor that runs these flows
        self._hub = share._hub if share else {
            'client': G.Client(),
            'relay': None,
            'consoles': [],
            'console': None,
            'signin': None,             # {'user_code', 'verification_uri', 'expires'} while a sign-in waits
            'task': None,               # the running or last task
            'download': None,           # the open ps5link.Download
            'saves': [],                # the game's save entries while the page asks which one (several PS5 users)
            'chosen': None,
        }
        self.lock = share.lock if share else threading.RLock()
        self.choice = share.choice if share else threading.Event()  # set by choose() or cancel() while a download waits
        self.cancelled = share.cancelled if share else threading.Event()

    def _shared(name):
        return property(lambda self: self._hub[name], lambda self, v: self._hub.__setitem__(name, v))

    client, relay, consoles, console = _shared('client'), _shared('relay'), _shared('consoles'), _shared('console')
    signin, task, download, saves, chosen = (_shared('signin'), _shared('task'), _shared('download'), _shared('saves'),
                                             _shared('chosen'))
    del _shared

    # ---- state for the page
    def state(self):
        with self.lock:
            c = self.console
            return {
                'garlic': {'signedIn': self.client.signed_in,
                           'username': (self.client.cred or {}).get('username') if self.client.signed_in else None,
                           'signin': self.signin},
                'consoles': self.consoles,
                'console': c,
                'paired': bool(c and L.paired(c)),
                'gtPairing': bool(c and L.garlictransfer_pairing(c)),
                'saves': self.saves,
                'task': self._task_view(),
                'libraries': libraries(self.game),
                'game': {'id': self.game.id, 'name': self.game.name},
            }

    def _task_view(self):
        t = self.task
        if not t:
            return None
        return {k: t[k] for k in ('id', 'kind', 'stage', 'message', 'progress', 'error', 'code', 'result', 'running',
                                  'started', 'wait', 'game')} | \
            {'stageElapsed': int(time.time() - t['stageSince']), 'log': t['log'][-60:]}

    # ---- task plumbing
    def _start(self, kind, fn):
        with self.lock:
            if self.task and self.task['running']:
                raise Busy('a task is already running: %s' % self.task['kind'])
            t = {'id': int(time.time() * 1000), 'kind': kind, 'stage': 'starting', 'message': '', 'progress': None,
                 'error': None, 'code': None, 'result': None, 'running': True, 'started': time.time(),
                 'stageSince': time.time(), 'wait': None, 'log': [],
                 'game': {'id': self.game.id, 'name': self.game.name} if kind in ('download', 'decrypt', 'send') else None}
            self.task = t
            self.cancelled.clear()

        def run():
            try:
                t['result'] = fn(t)
                t['stage'] = 'done'
            except Failure as e:        # a failure the page explains by its code
                t['code'], t['error'] = e.code, str(e)
                t['stage'] = 'failed'
                self._log(t, 'Error %s: %s' % (e.code, e))
            except G.NotSignedIn as e:
                t['code'], t['error'], t['stage'] = 'not_signed_in', str(e), 'failed'
            except Exception as e:      # shown to the user, with the traceback in the log
                t['error'] = str(e) or type(e).__name__
                t['stage'] = 'failed'
                self._log(t, traceback.format_exc(limit=3).strip().splitlines()[-1])
            finally:
                t['running'] = False
        threading.Thread(target=run, daemon=True).start()
        return t['id']

    def _log(self, t, line):
        line = str(line)[:500]
        t['log'].append(line)
        del t['log'][:-LOG_MAX]

    def _say(self, t, stage=None, message=None, progress=None):
        if stage and stage != t['stage']:
            t['stage'], t['stageSince'] = stage, time.time()
        if message is not None:
            if message != t['message']:     # progress updates repeat their message: log it once
                self._log(t, message)
            t['message'] = message
        if progress is not None:
            t['progress'] = progress

    def _garlic_progress(self, t, what):
        def on(p):
            st = p.get('stage')
            if st == 'uploading':
                self._say(t, 'uploading', 'Uploading %s to GarlicSaves' % what,
                          {'done': p['sent'], 'total': p['size']})
            elif st == 'queued':
                pos = p.get('position')
                self._say(t, 'queued', 'Waiting in the GarlicSaves queue%s' % (' (position %s)' % pos if pos else ''), None)
            elif st == 'running':
                self._say(t, 'running', 'GarlicSaves is processing %s' % what, None)
            elif st == 'downloading':
                self._say(t, 'downloading', 'Downloading the result from GarlicSaves', None)
            elif st == 'rate_limited':
                self._say(t, 'waiting', 'GarlicSaves asks to wait %s s (job limit)' % p.get('wait'), None)
            elif st == 'encrypting':
                self._say(t, 'encrypting', 'Encrypting %s' % p.get('folder'), None)
        return on

    def _relay(self, t):
        if not self.client.signed_in:
            raise G.NotSignedIn('sign in to GarlicSaves first')
        if self.relay is None or self.relay.client is not self.client:
            self.relay = keyrelay.KeyRelay(self.client, log=lambda m: self._log(self.task, '[claves] ' + m))
        return self.relay

    # ---- GarlicSaves sign-in
    def sign_in(self):
        def run(t):
            self._say(t, 'code', 'Asking GarlicSaves for a code')
            c = self.client.start_sign_in()
            self.signin = {'user_code': c['user_code'], 'verification_uri': c['verification_uri'],
                           'expires': time.time() + c['expires_in']}
            self._say(t, 'waiting', 'Open %s and enter the code %s' % (c['verification_uri'], c['user_code']))
            interval = c['interval']
            try:
                while time.time() < self.signin['expires']:
                    time.sleep(interval)
                    r = self.client.check_sign_in(c['device_code'])
                    if r == 'slow_down':
                        interval += 5
                    elif isinstance(r, dict):
                        self._say(t, 'done', 'Signed in as %s' % (r.get('username') or 'user'))
                        return {'username': r.get('username')}
                raise G.GarlicError('the code expired; sign in again')
            finally:
                self.signin = None
        return self._start('signin', run)

    def sign_out(self):
        with self.lock:
            if self.task and self.task['running']:
                raise Busy('wait for the running task to finish')
            self.client.sign_out()
            if self.relay:
                self.relay.close()
                self.relay = None

    # ---- PS5
    def discover(self, target=None):
        def run(t):
            self._say(t, 'searching', 'Looking for PS5 consoles on the network')
            found = L.discover(target)
            with self.lock:
                self.consoles = found
                if self.console:
                    self.console = next((c for c in found if c['hostId'] == self.console['hostId']), self.console)
                elif len(found) == 1:
                    self.console = found[0]
            self._say(t, 'done', '%d console(s) found' % len(found))
            return {'count': len(found)}
        return self._start('discover', run)

    def select(self, host_id):
        with self.lock:
            c = next((c for c in self.consoles if c['hostId'] == host_id), None)
            if not c:
                raise ValueError('unknown console')
            self.console = c

    def pair(self):
        c = self._need_console()

        def run(t):
            relay = self._relay(t)
            self._say(t, 'pairing', 'On the PS5: Settings > System > System Software > Data Transfer, then choose “GarlicTransfer Pairing”')
            L.pair(c, relay, lambda e: self._say(t, None, e.get('message')) if e.get('message') else None,
                   lambda line: self._log(t, line))
            return {'paired': True}
        return self._start('pair', run)

    def copy_pairing(self):
        c = self._need_console()
        L.copy_garlictransfer_pairing(c)

    def _need_console(self):
        if not self.console:
            raise ValueError('choose a console first')
        return self.console

    def start_download(self):
        """Download the game's saves from the PS5 and decrypt them, in one task, as one Data Transfer session.

        The PS5 lists its saves; when one PS5 user has saves of the game they are downloaded straight away, when several
        do the page asks which (stage 'choose', answered by choose()) while the PS5 waits in transfer mode. Before the
        power prompt, with nothing downloaded yet, a key request GarlicSaves answered too slowly or rate limited gets
        one automatic retry; anything later, or any other failure, ends the task with its code."""
        c = self._need_console()
        if not L.paired(c):
            raise ValueError('pair this PS5 first')
        if not (self.task and self.task['running']):
            self.cancel()               # a download left open is closed first

        def run(t):
            relay = self._relay(t)
            free = shutil.disk_usage(L.DATA if L.DATA.exists() else L.DATA.anchor).free
            if free < DOWNLOAD_ROOM:
                raise Failure('no_space', '%.1f GB free in %s; %.0f GB are needed'
                              % (free / 2**30, L.DATA, DOWNLOAD_ROOM / 2**30))
            lib = L.new_library(self.game.id)
            tries = 0
            while True:
                tries += 1
                t0 = time.monotonic()
                r = self._download_try(t, c, relay, lib)
                if not r['error']:
                    break
                tried = relay.since(t0)
                for d in tried:
                    if d.reason or d.late():
                        self._log(t, '[claves] ' + d.summary())
                code = download_error(r['error'], r['stage'], tried)
                early = r['stage'] in ('connecting', 'starting') and not r['entries']
                if self.cancelled.is_set():
                    raise Failure('cancelled', r['error'])
                if tries == 1 and early and code == 'key_timeout':
                    self._say(t, 'retrying', 'GarlicSaves was slow with the keys; trying again in %d s'
                              % KEY_RETRY_WAIT)
                    wait = KEY_RETRY_WAIT
                elif tries == 1 and early and code == 'key_rate_limited':
                    left = next((d.limit_left() for d in tried if d.reason == 'rate_limited'), None)
                    if left is not None and left > LIMIT_MAX:
                        raise Failure(code, r['error'])
                    wait = min(LIMIT_WAIT if left is None else left, LIMIT_MAX)
                    self._say(t, 'retrying', 'GarlicSaves asks to wait; trying again in %d s' % wait)
                else:
                    raise Failure(code, r['error'])
                if self._pause(t, wait):
                    raise Failure('cancelled', r['error'])
                for p in list(lib.iterdir()):           # nothing usable was downloaded: start the attempt afresh
                    shutil.rmtree(p) if p.is_dir() else p.unlink()
            entry = r['entry']
            imgs = L.images_dir(lib, entry['owner'], entry['title'])
            files = sorted(p for p in imgs.glob('sdimg_*') if p.is_file()) if imgs.is_dir() else []
            if not files:
                raise Failure('download_failed', 'the PS5 sent no file of the save')
            self._keep_originals(lib, files)
            meta = {'console': c, 'owner': entry['owner'], 'userName': entry['userName'], 'title': entry['title'],
                    'entryId': entry['id'], 'images': str(imgs),
                    'downloaded': dt.datetime.now().isoformat(timespec='seconds')}
            (lib / META).write_text(json.dumps(meta, indent=2), 'utf-8')
            return self._decrypt(t, lib, imgs)
        return self._start('download', run)

    def _download_try(self, t, c, relay, lib):
        """One Data Transfer session: {'error', 'stage' (last stage reached), 'entries', 'entry' (the one downloaded)}."""
        r = {'error': None, 'stage': 'connecting', 'entries': [], 'entry': None}

        def on_event(e):
            typ = e.get('type')
            if typ == 'powerRequired':
                r['stage'] = 'power'
                self._say(t, 'power', 'Press the PS5’s power button (on the console) for one second, then let go')
            elif typ == 'status':
                step = e.get('step')
                if step == 3:
                    r['stage'] = 'reading_list'
                    self._say(t, 'reading_list', 'Reading the PS5’s save list')
                elif step == 4:
                    r['stage'] = 'downloading'
                    self._say(t, 'downloading', 'Downloading the save', None)
                elif e.get('message'):
                    self._log(t, e['message'])
            elif typ == 'file-progress':
                done, total = e.get('received') or e.get('done') or e.get('bytes'), e.get('size') or e.get('total')
                if isinstance(done, int) and isinstance(total, int) and total:
                    t['progress'] = {'done': done, 'total': total}
            elif typ == 'log' and e.get('message'):
                self._log(t, e['message'])

        self._say(t, 'connecting', 'Connecting to the PS5')
        d = L.Download(c, relay, lib, on_event, lambda line: self._log(t, line))
        self.download = d
        try:
            while not d.ready.wait(0.5):
                if self.cancelled.is_set():
                    d.cancel()
            if d.error or d.done.is_set():
                r['error'] = d.error or 'the PS5 ended the download before listing its saves'
                return r
            r['entries'] = d.entries
            saves = d.game_saves(self.game.titles)
            if not saves:
                d.finish()
                d.done.wait(60)
                raise Failure('no_save', 'the PS5 has no %s saves' % self.game.name)
            entry = saves[0] if len(saves) == 1 else self._ask_profile(t, d, saves)
            self._say(t, 'downloading', 'Downloading the saves of %s' % entry['userName'])
            d.choose([entry['id']])
            while not d.ready.wait(0.5):
                if self.cancelled.is_set():
                    d.cancel()
            if d.error:
                r['error'], r['stage'] = d.error, 'downloading'
                return r
            d.finish()
            self._say(t, 'downloaded', 'Download complete. The PS5 leaves Data Transfer and restarts.')
            d.done.wait(60)
            r['entry'] = entry
            return r
        finally:
            if not d.done.is_set() and (r['error'] or self.cancelled.is_set()):
                d.cancel()
            self.download, self.saves = None, []

    def _ask_profile(self, t, d, saves):
        """Several PS5 users have saves of the game: the page asks which, while the PS5 waits in transfer mode."""
        self.chosen = None
        self.choice.clear()
        self.saves = saves
        self._say(t, 'choose', 'Choose the PS5 profile whose saves you want')
        while not self.choice.wait(0.5):
            if d.done.is_set():
                raise Failure('download_failed', 'the PS5 ended the download while you chose the profile')
        entry = next((s for s in saves if self.chosen is not None and int(s['id']) == int(self.chosen)), None)
        if not entry:
            d.cancel()
            raise Failure('cancelled', 'no profile was chosen')
        return entry

    def choose(self, entry_id):
        t = self.task
        if not (t and t['running'] and t['stage'] == 'choose'):
            raise ValueError('no download is waiting for a profile')
        if not any(int(s['id']) == int(entry_id) for s in self.saves):
            raise ValueError('unknown entry')
        self.chosen = int(entry_id)
        self.choice.set()

    def _pause(self, t, seconds):
        """Wait before an automatic retry, counting down in the task. True when Cancel ended it."""
        end = time.monotonic() + seconds
        try:
            while (left := end - time.monotonic()) > 0:
                t['wait'] = int(left + 0.99)
                if self.cancelled.wait(min(1.0, left)):
                    return True
            return False
        finally:
            t['wait'] = None

    @staticmethod
    def _keep_originals(lib, files):
        """The PS5's own files, kept in lib/original: copied whole into original.part with their hashes, then renamed,
        so a full drive never leaves a backup with half a file in it."""
        part, keep = lib / 'original.part', lib / 'original'
        if keep.exists():
            return
        if part.exists():
            shutil.rmtree(part)
        try:
            part.mkdir()
            sums = {}
            for f in files:
                shutil.copyfile(f, part / f.name)
                sums[f.name] = {'size': f.stat().st_size, 'sha256': _sha256(part / f.name)}
            (part / 'hashes.json').write_text(json.dumps(sums, indent=2), 'utf-8')
            part.rename(keep)
        except BaseException:
            shutil.rmtree(part, ignore_errors=True)
            raise

    def decrypt_library(self, lib):
        lib = Path(lib)

        def run(t):
            meta = json.loads(meta_file(lib).read_text('utf-8'))
            return self._decrypt(t, lib, _images(lib, meta))
        return self._start('decrypt', run)

    def _decrypt(self, t, lib, imgs):
        self._say(t, 'decrypting', 'Decrypting the saves with GarlicSaves (this can take a few minutes)')
        out = lib / 'decrypted.zip'
        C.decrypt_download(self.client, self.game, str(imgs), str(out), self._garlic_progress(t, 'the saves'))
        self._say(t, 'done', 'Saves decrypted and ready to edit')
        return {'zip': str(out), 'library': str(lib)}

    def send(self, lib, edited_zip):
        lib = Path(lib)
        meta = json.loads(meta_file(lib).read_text('utf-8'))
        console = meta['console']

        def run(t):
            relay = self._relay(t)
            work = lib / 'encrypted'
            src = Path(edited_zip).stat()
            stamp = {'zip': Path(edited_zip).name, 'size': src.st_size, 'mtime': int(src.st_mtime)}
            with zipfile.ZipFile(edited_zip) as z:
                folders = self.game.images_in({n.split('/', 1)[0] for n in z.namelist()})
            images = {f: str(work / f) for f in folders}
            done = work / 'source.json'
            if done.is_file() and json.loads(done.read_text('utf-8')) == stamp and all(Path(p).is_file() for p in images.values()):
                self._say(t, 'encrypting', 'This save was already encrypted: reusing it without GarlicSaves')
            else:                       # a retried send of the same edited zip skips GarlicSaves (stamp above)
                if work.exists():
                    shutil.rmtree(work)
                self._say(t, 'encrypting', 'Encrypting the edited save with GarlicSaves')
                images = C.encrypt_images(self.client, self.game, str(edited_zip), str(work),
                                          self._garlic_progress(t, 'the save'))
                done.write_text(json.dumps(stamp), 'utf-8')
            if self.game.each:          # the images this edit leaves alone go back as downloaded, not as an earlier edit left them
                images = {p.name: str(p) for p in (lib / 'original').glob('sdimg_*')} | images
            C.install_images(images, str(_images(lib, meta)), str(lib / 'original'))
            self._check_originals(lib, images)
            if not self.client.alive():     # the keys come from there: don't let the player delete a save for nothing
                raise Failure('garlic_down', 'no answer from the GarlicSaves API; nothing was sent')
            # only now, with the save encrypted and the PS5's own copy safe here, may the player delete it on the PS5
            self.chosen = None
            self.choice.clear()
            self._say(t, 'delete_save', 'Save encrypted. Now delete the %s save on the PS5 and click “I’ve deleted it”'
                      % self.game.name)
            while not self.choice.wait(0.5):
                pass
            if self.cancelled.is_set() or self.chosen != 'deleted':
                raise Failure('cancelled', 'send cancelled before anything was deleted; the PS5 keeps its save')
            self._say(t, 'sending', 'On the PS5: Settings › System › System Software › Data Transfer, then choose “Savesmith”. '
                      'Don’t press the power button: Savesmith does it by itself.')
            t0 = time.monotonic()
            try:
                L.upload(console, relay, lib, meta['owner'], meta['title'], meta['entryId'], meta.get('userName'),
                         lambda e: self._say(t, 'done' if e.get('type') == 'done' else None, e.get('message'))
                         if e.get('message') else None,
                         lambda line: self._log(t, line))
            except RuntimeError as e:
                tried = relay.since(t0)
                code = send_error(tried)
                if not code:
                    raise
                raise Failure(code, '%s [%s]' % (e, tried[-1].summary())) from None
            return {'sent': True}
        return self._start('send', run)

    def save_deleted(self):
        """The player deleted the game's save on the PS5: the waiting send-back goes on."""
        t = self.task
        if not (t and t['running'] and t['kind'] == 'send' and t['stage'] == 'delete_save'
                and t['game']['id'] == self.game.id):
            raise ValueError('no send-back is waiting')
        self.chosen = 'deleted'
        self.choice.set()

    @staticmethod
    def _check_originals(lib, images):
        """The PS5's own copy of every file that goes back must be here, whole, before the player deletes it there."""
        keep = lib / 'original'
        sums = json.loads((keep / 'hashes.json').read_text('utf-8')) if (keep / 'hashes.json').is_file() else {}
        for name in images:
            f = keep / name
            if not f.is_file() or (name in sums and f.stat().st_size != sums[name]['size']):
                raise Failure('no_backup', 'the original copy of %s is missing from %s' % (name, keep))

    def cancel(self):
        """Stop the running download or retry wait, and close any Data Transfer session left open."""
        self.cancelled.set()
        self.chosen = None
        self.choice.set()
        d = self.download
        if d:
            d.cancel()
            self.download, self.saves = None, []


def _sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def libraries(game):
    """The game's downloads made by Savesmith, newest first: [{'library', 'zip', 'edited': [...], 'meta'}]."""
    root = L.downloads_root(game.id)
    out = []
    if not root.is_dir():
        return out
    for d in sorted(root.iterdir(), reverse=True):
        mf = meta_file(d)
        if not mf.is_file():
            continue
        try:
            meta = json.loads(mf.read_text('utf-8'))
        except (OSError, ValueError):
            continue
        out.append({'library': str(d), 'zip': str(d / 'decrypted.zip') if (d / 'decrypted.zip').is_file() else None,
                    'edited': sorted((str(p) for p in d.glob('edited-*_dec.zip')), reverse=True),
                    'userName': meta.get('userName'), 'title': meta.get('title'),
                    'console': (meta.get('console') or {}).get('name'), 'downloaded': meta.get('downloaded')})
    return out
