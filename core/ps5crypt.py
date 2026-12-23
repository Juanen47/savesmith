"""Decrypt and encrypt PS5 saves through GarlicSaves, around a Data Transfer download folder.

Every function takes the game's games.PS5Game (title IDs, image names). The notes below use KCD2 as the example.

GarlicTransfer (PS5 Data Transfer) still moves the saves between the PS5 and this computer. Its downloads are in
<output>/Saves/<user>/<title>/sdimg_* (output from %APPDATA%/garlic-transfer/config.ini, Documents/GarlicTransfer by
default). Each sdimg_* file is one encrypted save image (sdimg_playline0 holds every game save, about 530 MB;
sdimg_sce_bu_playline0 is the PS5's backup copy of it; *_profiles are the game settings).

decrypt_download(): sends sdimg_playline0 to GarlicSaves and builds the same zip GarlicTransfer's decrypt gives
  (sdimg_playline0/... and sdimg_sce_bu_playline0/...). The backup's decrypted content is the same save data, so it is
  rebuilt from the main copy (only chives.json's encrypted_name differs), which halves the upload.
encrypt_zip(): encrypts the edited sdimg_playline0 and sdimg_sce_bu_playline0 folders of a decrypted zip for the save's
  own PSN account (read from its param.sfo), and writes a zip with the four encrypted images (the profiles are copied
  from the download unchanged), ready for GarlicTransfer to send to the PS5.
"""
import configparser
import datetime as dt
import io
import json
import os
import re
import shutil
import tempfile
import zipfile

import garlic_client as G

MAX_UNPACKED = 4 * 1024 ** 3


def transfer_root():
    ini = os.path.join(os.environ.get('APPDATA', ''), 'garlic-transfer', 'config.ini')
    try:
        text = open(ini, encoding='utf-8').read()
        cp = configparser.ConfigParser(interpolation=None)
        cp.read_string('[x]\n' + text)
        out = cp['x'].get('output')
        if out and os.path.isdir(out):
            return out
    except (OSError, configparser.Error):
        pass
    d = os.path.join(os.path.expanduser('~'), 'Documents', 'GarlicTransfer')
    return d if os.path.isdir(d) else None


def downloads(game, root=None):
    """The game's save downloads in GarlicTransfer's folder: [{'dir', 'user', 'title', 'time', 'files'}], newest first."""
    root = root or transfer_root()
    out = []
    if not root:
        return out
    saves = os.path.join(root, 'Saves')
    for user in (os.listdir(saves) if os.path.isdir(saves) else []):
        for title in game.titles:
            d = os.path.join(saves, user, title)
            if os.path.isfile(os.path.join(d, game.main)):
                files = sorted(f for f in os.listdir(d) if f.startswith('sdimg_'))
                out.append({'dir': d, 'user': user, 'title': title, 'files': files,
                            'time': int(os.path.getmtime(os.path.join(d, game.main)))})
    out.sort(key=lambda x: -x['time'])
    return out


def _safe_extract(zf, dest):
    infos = zf.infolist()
    if not infos or len(infos) > 20000 or sum(i.file_size for i in infos) > MAX_UNPACKED:
        raise G.GarlicError('unexpected decrypt result size')
    for i in infos:
        n = i.filename.replace('\\', '/')
        if n.startswith('/') or ':' in n or '..' in n.split('/'):
            raise G.GarlicError('unsafe path in decrypt result')
    zf.extractall(dest)


def _find_save_folder(root):
    """The folder of the decrypt result that holds sce_sys/param.sfo (the result's top folder)."""
    for d, ds, fs in os.walk(root):
        if os.path.isfile(os.path.join(d, 'sce_sys', 'param.sfo')):
            return d
    raise G.GarlicError('the decrypt result has no sce_sys/param.sfo')


def _chives(data, name):
    """chives.json with encrypted_name set to name (bytes in, bytes out)."""
    d = json.loads(data.decode('utf-8'))
    d['encrypted_name'] = name
    return (json.dumps(d, indent=2) + '\n').encode('utf-8')


def decrypt_download(client, game, download_dir, out_zip, on_progress=None):
    """Decrypt the main image and rebuild the backup from it or, for a game with `each`, decrypt every save image."""
    images = [(i, (i,)) for i in game.images_in(os.listdir(download_dir))] if game.each else [(game.main, game.folders)]
    if not images or not os.path.isfile(os.path.join(download_dir, images[0][0])):
        raise G.GarlicError('no %s in %s' % (game.main, download_dir))
    tmp_out = out_zip + '.part'
    with zipfile.ZipFile(tmp_out, 'w', zipfile.ZIP_STORED) as out:
        for name, folders in images:
            _decrypt_image(client, game, os.path.join(download_dir, name), folders, out, on_progress)
    os.replace(tmp_out, out_zip)
    return out_zip


def _decrypt_image(client, game, image, folders, out, on_progress):
    """Decrypt one image and add it to the zip `out` under each of `folders`."""
    with tempfile.TemporaryDirectory(prefix='savesmith-dec-') as tmp:
        res = os.path.join(tmp, 'result.zip')
        client.run('decrypt', image, os.path.basename(image), res, {'include_sce_sys': 'true', 'platform': 'ps5'}, on_progress)
        if on_progress:
            on_progress({'stage': 'unpacking'})
        ex = os.path.join(tmp, 'x')
        with zipfile.ZipFile(res) as z:
            _safe_extract(z, ex)
        top = _find_save_folder(ex)
        if game.save_ext and not any(f.endswith(game.save_ext) for f in os.listdir(top)):
            raise G.GarlicError('the decrypt result holds no %s saves (%s)' % (game.name, game.save_ext))
        for folder in folders:
            for d, ds, fs in os.walk(top):
                ds.sort()
                for f in sorted(fs):
                    p = os.path.join(d, f)
                    rel = os.path.relpath(p, top).replace('\\', '/')
                    with open(p, 'rb') as fh:
                        data = fh.read()
                    if rel == 'chives.json':
                        data = _chives(data, folder)
                    out.writestr('%s/%s' % (folder, rel), data)


def account_of(sfo):
    """The PSN account ID as GarlicSaves' encrypt takes it (16 hex, in param.sfo's byte order)."""
    for off in (0x1b8, 0x15c):
        v = sfo[off:off + 8]
        if any(v) and v != b'SAVEDATA':
            return v.hex()
    raise G.GarlicError('no account ID in param.sfo')


def encrypt_images(client, game, dec_zip, out_dir, on_progress=None):
    """Encrypt the sdimg_playline0 and sdimg_sce_bu_playline0 folders of a decrypted zip for the save's own PSN account
    (from its param.sfo) into out_dir. Returns {name: path}. Each image must come back the size its chives.json says."""
    os.makedirs(out_dir, exist_ok=True)
    images = {}
    with zipfile.ZipFile(dec_zip) as z, tempfile.TemporaryDirectory(prefix='savesmith-enc-') as tmp:
        names = z.namelist()
        folders = game.images_in({n.split('/', 1)[0] for n in names})
        if not folders:
            raise G.GarlicError('the zip holds no save of %s' % game.name)
        account = account_of(z.read(folders[0] + '/sce_sys/param.sfo'))
        for folder in folders:
            members = [n for n in names if n.startswith(folder + '/') and not n.endswith('/')]
            if not members:
                raise G.GarlicError('%s is not in the zip' % folder)
            work = os.path.join(tmp, folder + '.zip')
            with zipfile.ZipFile(work, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as wz:
                for n in sorted(members):
                    wz.writestr(n, z.read(n))
            if on_progress:
                on_progress({'stage': 'encrypting', 'folder': folder})
            res = os.path.join(tmp, folder + '.result.zip')
            client.run('encrypt', work, 'workspace.zip', res, {'account_id': account, 'platform': 'ps5'}, on_progress)
            img = os.path.join(out_dir, folder)
            with zipfile.ZipFile(res) as rz:
                files = [i for i in rz.infolist() if not i.is_dir()]
                if len(files) != 1:
                    raise G.GarlicError('unexpected encrypt result')
                with rz.open(files[0]) as src, open(img + '.part', 'wb') as dst:
                    shutil.copyfileobj(src, dst)
            want = None
            if folder + '/chives.json' in names:
                want = json.loads(z.read(folder + '/chives.json')).get('original_image_size_bytes')
            got = os.path.getsize(img + '.part')
            with open(img + '.part', 'rb') as f:
                head = f.read(2)
            if got < 0x1000 or head == b'PK' or (want and got != want):
                os.remove(img + '.part')
                raise G.GarlicError('the encrypted image of %s is not the expected size (%d, expected %s)' % (folder, got, want))
            os.replace(img + '.part', img)
            images[folder] = img
    return images


def encrypt_zip(client, game, dec_zip, download_dir, out_zip, on_progress=None):
    """encrypt_images() plus the download's unchanged profiles, in one zip for GarlicTransfer."""
    with tempfile.TemporaryDirectory(prefix='savesmith-encz-') as tmp:
        images = encrypt_images(client, game, dec_zip, tmp, on_progress)
        tmp_out = out_zip + '.part'
        with zipfile.ZipFile(tmp_out, 'w', zipfile.ZIP_STORED, allowZip64=True) as out:
            for name in game.folders + game.extras:
                src = images.get(name) or os.path.join(download_dir, name)
                if not os.path.isfile(src):
                    raise G.GarlicError('%s is missing from the download folder' % name)
                out.write(src, name)
        os.replace(tmp_out, out_zip)
    return out_zip


def install_images(images, download_dir, backup_dir):
    """Put the encrypted images in the download folder for the send-back, keeping the downloaded ones in backup_dir
    (only the first time: the backup is always the PS5's own copy)."""
    os.makedirs(backup_dir, exist_ok=True)
    for name, src in images.items():
        dst = os.path.join(download_dir, name)
        keep = os.path.join(backup_dir, name)
        if os.path.isfile(dst) and not os.path.isfile(keep):
            shutil.copyfile(dst, keep)
        shutil.copyfile(src, dst + '.part')
        os.replace(dst + '.part', dst)


def stamp():
    return dt.datetime.now().strftime('%Y%m%d-%H%M%S')
