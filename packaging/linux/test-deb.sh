#!/bin/bash
# Installs the package in a clean system, uses it as a normal user, updates it and removes it. Run it in a container:
#
#   docker run --rm -v "$PWD:/src:ro" ubuntu:22.04 bash /src/packaging/linux/test-deb.sh /src/dist/savesmith_<version>_amd64.deb
set -euo pipefail
DEB=$1
PY=/opt/savesmith/python/bin/python3.13
export DEBIAN_FRONTEND=noninteractive
as_user() { su tester -s /bin/bash -c "$1"; }
fail() { echo "FAILED: $*" >&2; cat /home/tester/Documentos/Savesmith/logs/savesmith.log 2>/dev/null; exit 1; }

apt-get update -qq
apt-get install -y -qq "$DEB" curl > /dev/null
useradd -m tester
as_user 'mkdir ~/.config ~/Documentos && echo "XDG_DOCUMENTS_DIR=\"\$HOME/Documentos\"" > ~/.config/user-dirs.dirs'

start() {
    as_user 'cd / && BROWSER=true setsid savesmith --log > /dev/null 2>&1 < /dev/null &'
    for _ in $(seq 30); do curl -fs http://127.0.0.1:8765/api/ping > /dev/null && return; sleep 0.5; done
    fail 'Savesmith did not start'
}
stopped() {
    for _ in $(seq 20); do curl -fs http://127.0.0.1:8765/api/ping > /dev/null || return 0; sleep 0.5; done
    fail "$1 left Savesmith running"
}

echo '== starts as a normal user, with its log and data in the documents folder'
start
for page in '' kcd2/ eldenring/ lotf/; do curl -fsS -o /dev/null "http://127.0.0.1:8765/$page"; done
grep -q 'Savesmith at' /home/tester/Documentos/Savesmith/logs/savesmith.log || fail 'no log'
[ ! -e /home/tester/Documents ] || fail 'it made a Documents folder'

echo '== opens the PS5 ports as a normal user: pairing, then sending'
as_user "PYTHONNOUSERSITE=1 $PY - " <<'PYEOF' || fail 'the PS5 ports'
import sys, threading
sys.path.insert(0, '/opt/savesmith/core')
import ps5link as L

class Relay:
    port = 9
console = {'host': '127.0.0.1', 'hostId': 'aabbccddeeff', 'firmware': '14420000'}
events, lines = [], []
try:
    L.pair(console, Relay, events.append, lines.append, duration=1)
except RuntimeError:
    pass                                        # there is no PS5 here: listening is all it can do
assert any('listener ready' in str(e.get('message')) for e in events), (events, lines)

proc = L._spawn(['poc.dt_source'], {'DT_LOG': L.DATA / 'test.log', 'DT_EXIT_ON_EOF': '1'})
threading.Timer(4, proc.kill).start()
L._pump(proc, events.append, lines.append)
assert any('source listening on 1004' in x for x in lines) and any('UDP 1006' in x for x in lines), lines
print('ports ok')
PYEOF

echo '== an update stops the running one and keeps the permission'
apt-get install -y -qq --reinstall "$DEB" > /dev/null
stopped 'the update'
getcap "$PY" | grep -q cap_net_bind_service || fail 'the update lost the permission'
start

echo '== removing it stops it, deletes the program and keeps the data'
apt-get remove -y -qq savesmith > /dev/null
stopped 'the removal'
[ ! -e /opt/savesmith ] || fail "left behind: $(find /opt/savesmith | head)"
[ -s /home/tester/Documentos/Savesmith/logs/savesmith.log ] || fail 'the data is gone'
echo 'package ok'
