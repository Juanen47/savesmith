"""PS5 link: discovery, pairing, download and send-back of game saves.

Runs GarlicTransfer's Data Transfer modules (vendor/poc, GPL-3.0) as subprocesses, the way GarlicTransfer's own app
does (electron/main.cjs), with the key oracle pointed at keyrelay.KeyRelay (GarlicSaves ppr_derive jobs):

  discover()            python -m poc.dt_discovery --routes ... -> consoles
  pair(console)         python -m poc.dt_pair -     (JSON on stdin) -> pairing-prefix.bin for this PS5
  Download(console)     python -m poc.dt_backend download -  with waitForSelection: events on stdout, the chosen
                        entries on stdin, then {"action": "finish"} (the PS5 reboots out of Data Transfer)
  upload(...)           python -m poc.dt_metadata ... then python -m poc.dt_source (the PC acts as the source PS5)

Data lives in ~/Documents/Savesmith (DATA): pairings/<HOSTID>-<FW>/pairing-prefix.bin (shared by every game),
downloads/<game>/<stamp>/ (the download
library: Transfer-Metadata/ and Saves/<user>/<title>/sdimg_*).
"""
import datetime as dt
import ipaddress
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path


def moved_dir(new, old):
    """`new`, after moving `old` there once if only `old` exists (Savesmith was called Forja up to 0.1.0). If the move
    fails (a file is open), `old` is used as it is, so nothing is lost."""
    if not os.path.exists(new) and os.path.isdir(old):
        try:
            os.rename(old, new)
        except OSError:
            return old
    return new


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent              # the repository: core/, vendor/, games/
VENDOR = ROOT / 'vendor'
DATA = Path(os.environ.get('SAVESMITH_DATA') or moved_dir(str(Path.home() / 'Documents' / 'Savesmith'),
                                                         str(Path.home() / 'Documents' / 'Forja')))
NOWIN = 0x08000000 if os.name == 'nt' else 0
GT_PAIRINGS = Path(os.environ.get('APPDATA', '')) / 'garlic-transfer' / 'pairings'


def _env(extra=None):
    e = dict(os.environ, PYTHONPATH=str(VENDOR), PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')
    e.update({k: str(v) for k, v in (extra or {}).items()})
    return e


def _spawn(args, extra_env=None, stdin=subprocess.PIPE):
    return subprocess.Popen([sys.executable, '-u', '-m'] + args, cwd=str(DATA), env=_env(extra_env), stdin=stdin,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8',
                            errors='replace', creationflags=NOWIN, bufsize=1)


def _pump(proc, on_event, on_log):
    """Read JSON events from stdout (non-JSON lines go to on_log) and stderr lines to on_log, until the process ends."""
    def err():
        for line in proc.stderr:
            if line.strip():
                on_log(line.rstrip())
    t = threading.Thread(target=err, daemon=True)
    t.start()
    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            on_log(line)
            continue
        if isinstance(ev, dict):
            on_event(ev)
        else:
            on_log(line)
    proc.wait()
    t.join(timeout=2)
    return proc.returncode


# ---- discovery
def routes():
    out = []
    try:
        import psutil
        for addrs in psutil.net_if_addrs().values():
            for a in addrs:
                if getattr(a, 'family', None) == 2 and a.address and not a.address.startswith('127.'):
                    try:
                        net = ipaddress.IPv4Network('%s/%s' % (a.address, a.netmask or '255.255.255.0'), strict=False)
                    except ValueError:
                        continue
                    out.append({'bind': a.address, 'target': str(net.broadcast_address)})
    except ImportError:
        pass
    return out or [{'bind': '', 'target': '255.255.255.255'}]


def discover(target=None, timeout=3):
    r = [{'bind': '', 'target': target}] if target else routes()
    DATA.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([sys.executable, '-m', 'poc.dt_discovery', '--routes', json.dumps(r), '--timeout', str(timeout)],
                       cwd=str(DATA), env=_env(), capture_output=True, text=True, timeout=timeout + 20, creationflags=NOWIN)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout).strip()[-400:] or 'console discovery failed')
    return json.loads(p.stdout).get('consoles', [])


# ---- pairing
BUTTON_NOT_PRESSED = 0x12   # the PS5's own wait for its power button ran out


def pairing_path(console):
    return DATA / 'pairings' / ('%s-%s' % (console['hostId'].upper(), console['firmware'].upper())) / 'pairing-prefix.bin'


def _valid_prefix(p):
    try:
        return p.is_file() and not p.is_symlink() and p.stat().st_size == 32
    except OSError:
        return False


def paired(console):
    return _valid_prefix(pairing_path(console))


def garlictransfer_pairing(console):
    """GarlicTransfer's own pairing for this PS5 and firmware, if it has one (it can be copied with the user's OK)."""
    p = GT_PAIRINGS / ('%s-%s' % (console['hostId'].upper(), console['firmware'].upper())) / 'pairing-prefix.bin'
    return p if _valid_prefix(p) else None


def copy_garlictransfer_pairing(console):
    src = garlictransfer_pairing(console)
    if not src:
        raise RuntimeError('GarlicTransfer has no pairing for this PS5')
    dst = pairing_path(console)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return dst


def pair(console, relay, on_event, on_log, duration=300):
    dst = pairing_path(console)
    dst.parent.mkdir(parents=True, exist_ok=True)
    proc = _spawn(['poc.dt_pair', '-'])
    proc.stdin.write(json.dumps({'ps5Ip': console['host'], 'hostId': console['hostId'], 'systemVersion': console['firmware'],
                                 'oracleHost': '127.0.0.1', 'oraclePort': relay.port, 'prefixPath': str(dst),
                                 'duration': duration}) + '\n')
    proc.stdin.close()
    result = {'paired': False, 'error': None}

    def ev(e):
        if e.get('type') == 'paired':
            result['paired'] = True
        elif e.get('type') == 'error':
            result['error'] = str(e.get('message') or 'pairing failed')
        on_event(e)
    code = _pump(proc, ev, on_log)
    if code != 0 or not result['paired'] or not paired(console):
        raise RuntimeError(result['error'] or 'pairing ended without a pairing (exit %s)' % code)
    return dst


# ---- download
def downloads_root(game_id):
    return DATA / 'downloads' / game_id


def new_library(game_id):
    when = dt.datetime.now()
    while True:                         # two downloads in the same second get the next free second
        d = downloads_root(game_id) / when.strftime('%Y%m%d-%H%M%S')
        try:
            d.mkdir(parents=True, exist_ok=False)
            return d
        except FileExistsError:
            when += dt.timedelta(seconds=1)


class Download:
    """One Data Transfer download session. Events from the backend go to on_event; after 'ready' the caller picks
    entries with choose(ids) and ends the session with finish()."""

    def __init__(self, console, relay, library, on_event, on_log):
        self.console, self.library = console, Path(library)
        self.entries, self.users = [], []
        self.ready = threading.Event()
        self.done = threading.Event()
        self.error = None
        opts = {'oracleHost': '127.0.0.1', 'oraclePort': relay.port, 'clientHost': console['host'],
                'output': str(self.library), 'interface': '', 'hostId': console['hostId'],
                'systemVersion': console['firmware'], 'hardware': 0, 'approvalPrefixPath': str(pairing_path(console)),
                'waitForSelection': True}
        self.proc = _spawn(['poc.dt_backend', 'download', '-'])
        self.proc.stdin.write(json.dumps(opts) + '\n')
        self.proc.stdin.flush()
        self._on_event, self._on_log = on_event, on_log
        threading.Thread(target=self._run, daemon=True).start()

    def _event(self, e):
        t = e.get('type')
        if t == 'entries':
            self.entries = e.get('entries') or []
            self.users = e.get('users') or []
        elif t == 'ready':
            self.ready.set()
        elif t == 'error':
            self.error = str(e.get('message') or 'download failed')
        elif t == 'pairingRejected' and e.get('result') == BUTTON_NOT_PRESSED:
            return                  # says nothing about the pairing, which stays; the error comes in the next event
        elif t == 'pairingRejected':
            self.error = 'the PS5 refused the saved pairing: pair it again'
            try:
                pairing_path(self.console).rename(pairing_path(self.console).with_name('pairing-prefix.refused.bin'))
            except OSError:
                pass
        self._on_event(e)

    def _run(self):
        try:
            code = _pump(self.proc, self._event, self._on_log)
            if code != 0 and not self.error:
                self.error = 'the download ended with exit code %s' % code
        finally:
            self.ready.set()
            self.done.set()

    def game_saves(self, titles):
        """Save entries of the given title IDs, one per PS5 user who has them: [{'id', 'owner', 'userName', 'title', 'size', ...}]."""
        names = {u.get('id', '').lower(): u.get('name') for u in self.users}
        out = []
        for e in self.entries:
            if e.get('kind') == 'save' and e.get('title') in titles:
                out.append(dict(e, userName=names.get(str(e.get('owner', '')).lower(), e.get('owner'))))
        return out

    def choose(self, entry_ids):
        self.ready.clear()
        self.proc.stdin.write(json.dumps({'entryIds': [int(i) for i in entry_ids]}) + '\n')
        self.proc.stdin.flush()

    def finish(self):
        try:
            self.proc.stdin.write(json.dumps({'action': 'finish'}) + '\n')
            self.proc.stdin.flush()
            self.proc.stdin.close()
        except (OSError, ValueError):
            pass

    def cancel(self):
        try:
            self.proc.kill()
        except OSError:
            pass


def images_dir(library, owner, title):
    return Path(library) / 'Saves' / owner / title


# ---- send-back
def upload(console, relay, library, owner, title, entry_id, user_name, on_event, on_log, host_name='Savesmith'):
    """Send the save entry in `library` (its images already replaced by the edited, encrypted ones) to the PS5."""
    library = Path(library)
    meta_dir = library / 'Transfer-Metadata'
    gen_db, gen_manifest = meta_dir / 'generated-metadata.db', meta_dir / 'generated-upload-manifest.json'
    sys.path.insert(0, str(VENDOR))
    from poc.dt_layout import metadata_file  # noqa: E402
    source_db = metadata_file(library)
    args = ['poc.dt_metadata', '--output', str(gen_db), '--user-id', owner, '--assets', str(library),
            '--user-name', user_name or 'user', '--manifest-output', str(gen_manifest), '--source', str(source_db),
            '--entry-id', str(int(entry_id))]
    proc = _spawn(args, stdin=subprocess.DEVNULL)
    if _pump(proc, on_event, on_log) != 0:
        raise RuntimeError('could not prepare the send-back metadata (see the log)')
    on_log('[metadata] generated for entry %s' % entry_id)
    env = {
        'DT_METADATA': gen_db, 'DT_ASSETS': library, 'DT_MANIFEST': gen_manifest,
        'DT_USER_REGISTRY': meta_dir / 'user-registry.json', 'DT_UPLOAD_KIND': 'save',
        'DT_LOG': meta_dir / 'dt-source.log', 'DT_PAIRING_PREFIX': pairing_path(console),
        'DT_EXPECTED_HOST_ID': console['hostId'], 'DT_EXIT_ON_EOF': '1', 'DT_AUTO_POWER': '1',
        'DT_PORT': 1004, 'DT_DATA_PORT': 1005, 'DT_DISCOVERY_PORT': 1006, 'DT_HOST_NAME': host_name,
        'DT_ORACLE_HOST': '127.0.0.1', 'DT_ORACLE_PORT': relay.port, 'DT_SYSTEM_VERSION': console['firmware'],
    }
    # stdin stays open and unused: with DT_EXIT_ON_EOF the source ends when it closes, so it never outlives Savesmith,
    # and a closed stdin (DEVNULL) would end it at once
    proc = _spawn(['poc.dt_source'], env)
    state = {'sent': False, 'reboot': False, 'reboot_ok': False, 'done': False, 'error': None, 'power': False, 'data': False}

    def log(line):
        on_log(line)
        low = line.lower()
        if "type 'power'" in line:
            on_event({'type': 'status', 'message': 'The PS5 asks for its power button: Savesmith sends the signal itself.'})
        if '[dt] power-button simulation signalled' in line:
            state['power'] = True
        if '[data] connection from' in line:
            state['data'] = True
        if 'cmd=0xb3' in low:
            state['sent'] = True
            on_event({'type': 'status', 'message': 'Partida enviada. Esperando a que la PS5 se desconecte.'})
        if 'response complete cmd=0xb0' in low:
            state['reboot'] = True
        if state['reboot'] and 'response complete cmd=0x93' in low:
            state['reboot_ok'] = True
        # done: the PS5 took the save (0xb3) and then answered 0x94. A PS5 that rebooted once on the way (0xb0, then
        # 0x93; firmware 14.42 does) sends no '[cmd] session ended' afterwards, so 0x94 decides either way
        if (state['sent'] and 'response complete cmd=0x94' in low) or \
                (state['sent'] and state['reboot_ok'] and '[cmd] session ended:' in line):
            state['done'] = True
            on_event({'type': 'done', 'message': 'Partida enviada a la PS5.'})
            proc.kill()
        elif not state['sent'] and not state['reboot'] and ('[cmd] session ended:' in line or '[data] session ended:' in line):
            if state['power'] and not state['data'] and 'after 0/24 bytes' in line:
                state['error'] = 'The PS5 closed Data Transfer right after the power button step, before asking for the save.'
            else:
                state['error'] = 'The PS5 closed the connection before it got the save. Open Data Transfer again.'
            proc.kill()
    _pump(proc, on_event, log)
    if not state['done']:
        raise RuntimeError(state['error'] or 'the send-back ended before the PS5 confirmed it')
    return True
