"""What a game's page needs from the server: its folder of files, its decrypted zips and its own API calls.

Each game has a module that defines PAGE = Page(...); webserver.py lists those modules.
"""
import os

import flows as F
import ps5link as L


class Zips:
    """The decrypted zips a game's page may open. Ids are what the page sends back; no other path is accepted."""

    def __init__(self, game, folders=()):
        self.game = game
        self.folders = folders          # [(folder, kind)] besides the PS5 downloads: 'file' or 'edited'

    def entries(self):
        """[(id, path, kind)]: the extra folders, then the PS5 downloads ('ps5') and their edited copies ('ps5-edited')."""
        found = []
        for d, kind in self.folders:
            if os.path.isdir(d):
                for n in sorted(os.listdir(d)):
                    p = os.path.join(d, n)
                    if n.lower().endswith('.zip') and os.path.isfile(p) and self._is_save(p):
                        found.append(('%s:%s' % (kind, n), p, kind))
        for lib in F.libraries(self.game):
            stamp = os.path.basename(lib['library'])
            for p, kind in ([(lib['zip'], 'ps5')] if lib['zip'] else []) + [(e, 'ps5-edited') for e in lib['edited']]:
                found.append(('ps5:%s/%s' % (stamp, os.path.basename(p)), p, kind))
        return found

    def _is_save(self, path):
        import zipfile
        try:
            with zipfile.ZipFile(path) as z:
                found = {m.split('/', 1)[0] for m in z.namelist() if '/' in m}
                return self.game.main in found or bool(self.game.each and self.game.images_in(found))
        except (zipfile.BadZipFile, OSError):
            return False

    def view(self):
        return [{'zip': i, 'name': os.path.basename(p), 'size': os.path.getsize(p), 'kind': k,
                 'edited': k in ('edited', 'ps5-edited')} for i, p, k in self.entries()]

    def path(self, zid):
        for i, p, _ in self.entries():
            if i == zid:
                return p
        raise LookupError('zip not found: %s' % zid)

    def id_of(self, path):
        return next((i for i, p, _ in self.entries() if os.path.abspath(p) == os.path.abspath(path)), None)

    def library_of(self, path):
        """The Savesmith download folder a zip belongs to, or None."""
        d = os.path.dirname(os.path.abspath(path))
        root = os.path.abspath(str(L.downloads_root(self.game.id)))
        return d if os.path.dirname(d) == root and F.meta_file(d).is_file() else None

    def library(self, stamp):
        for lib in F.libraries(self.game):
            if os.path.basename(lib['library']) == stamp:
                return lib['library']
        raise LookupError('download not found')


class Page:
    """gets: {'/api/x': fn(query)}, posts: {'/api/x': fn(body)}, both of the game alone; the PS5 calls are added here."""

    def __init__(self, game, ui, zips, gets, posts):
        self.game, self.ui, self.zips = game, os.path.abspath(ui), zips
        self.gets, self.posts, self.flows = gets, posts, None

    def connect(self, flows):
        fl = self.flows = flows
        self.gets = {'/api/zips': lambda q: self.zips.view(), '/api/state': lambda q: fl.state(), **self.gets}
        tasks = {
            '/api/garlic/signin': lambda b: fl.sign_in(),
            '/api/garlic/signout': lambda b: fl.sign_out(),
            '/api/ps5/discover': lambda b: fl.discover(b.get('target') or None),
            '/api/ps5/select': lambda b: fl.select(str(b['hostId'])),
            '/api/ps5/pair': lambda b: fl.pair(),
            '/api/ps5/use-gt-pairing': lambda b: fl.copy_pairing(),
            '/api/ps5/download': lambda b: fl.start_download(),
            '/api/ps5/choose': lambda b: fl.choose(int(b['entryId'])),
            '/api/ps5/cancel': lambda b: fl.cancel(),
            '/api/ps5/deleted': lambda b: fl.save_deleted(),
            '/api/ps5/decrypt': lambda b: fl.decrypt_library(self.zips.library(str(b['library']))),
            '/api/ps5/send': self._send_back,
        }
        self.posts = {**{k: (lambda b, f=f: {'ok': True, 'task': f(b)}) for k, f in tasks.items()}, **self.posts}

    def _send_back(self, body):
        edited = self.zips.path(body['zip'])
        lib = self.zips.library_of(edited)
        if not lib or not os.path.basename(edited).startswith('edited-'):
            raise ValueError('only an edited save from a PS5 download can be sent back')
        return self.flows.send(lib, edited)
