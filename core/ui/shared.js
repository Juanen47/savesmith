'use strict';
/* What every game's page shares: small helpers, the PS5 and GarlicSaves steps, downloads, the unsaved-changes bar and
   the last step. A game's index.html gives its data on <body> (GAME); its app.js defines:
   ICONS, state, changeList(), tabCount(tab), payload(), resetChanges(), saveLabel(save),
   VIEWS {saves, editor}, langChanged(), and calls start(). */

const GAME = { ...document.body.dataset };      // id, name, short, mb, deleteNote

const $ = (s, el = document) => el.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmtN = (n, max = 0) => Number(n).toLocaleString(I18N.locale, { minimumFractionDigits: 0, maximumFractionDigits: max });
// a number typed in the page's language: "7.777,8" in Spanish, "7,777.8" in English
function parseNumber(text) {
  const t = String(text).trim();
  const plain = I18N.lang === 'es' ? t.replace(/\./g, '').replace(',', '.') : t.replace(/,/g, '');
  return parseFloat(plain);
}

async function api(path, body) {
  const opt = body ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Savesmith': '1' }, body: JSON.stringify(body) } : {};
  const r = await fetch(path.slice(1), opt);
  const data = await r.json().catch(() => ({ error: 'invalid answer' }));
  if (!r.ok) throw new Error(T(data.error || r.statusText));
  return data;
}

function toast(msg) {
  const t = document.createElement('div');
  t.className = 'toast'; t.setAttribute('role', 'status'); t.textContent = msg;
  document.body.append(t); setTimeout(() => t.remove(), 3200);
}

// a yes/no question in the page's own dialog (translatable, and shown where the browser's confirm() isn't)
function ask(text, yes) {
  return new Promise(resolve => {
    const d = $('#ask');
    $('#ask-text').textContent = text;
    $('#ask-yes').textContent = yes;
    d.onclose = () => resolve(d.returnValue === 'yes');
    d.returnValue = '';
    d.showModal();
  });
}

const nChanges = n => (n === 1 ? T('1 change') : T('{0} changes', n));

/* ---------- navigation */
function setStep(n) {
  document.querySelectorAll('#steps li').forEach(li => {
    const s = +li.dataset.step;
    li.classList.toggle('done', s < n); li.classList.toggle('current', s === n);
    if (s === n) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current');
  });
  document.documentElement.style.setProperty('--progress', `${(n - 0.5) * 25}%`);
}

async function openZip(zip) {
  state.zip = zip; state.view = 'saves'; state.save = null; state.model = null; resetChanges();
  render(`<p class="loading">${esc(T('Reading the saves in the zip…'))}</p>`);
  try { state.saves = await api('/api/saves?zip=' + encodeURIComponent(zip)); }
  catch (e) { return render(`<p class="error">${esc(T('Could not read the zip: {0}', e.message))}</p>`); }
  if (state.saves.length) await openSave(state.saves[0].save, false); else draw();
}

async function openSave(save, confirmDrop = true) {
  if (confirmDrop && changeList().length && !await ask(T('This save has changes you haven’t saved. Discard them?'), T('Discard'))) return;
  state.save = save; state.model = null; resetChanges(); state.view = 'saves';
  draw();
  try { state.model = await api(`/api/save?zip=${encodeURIComponent(state.zip)}&save=${encodeURIComponent(save)}`); }
  catch (e) { toast(T('Could not open the save: {0}', e.message)); }
  draw();
}

/* ---------- views */
let shown = '';
function render(html) { shown = html; $('#app').innerHTML = html; }

const ZIP_KIND = { file: 'Decrypted', edited: 'Edited', ps5: 'PS5 download', 'ps5-edited': 'Edited (PS5)' };

function viewZips() {
  setStep(1);
  const list = state.zips.length ? state.zips.map(z => `
    <button class="zip" data-zip="${esc(z.zip)}">
      <strong>${esc(z.name)}</strong>
      <span class="pill">${esc(T(ZIP_KIND[z.kind] || 'Zip'))}</span>
      <small>${esc(z.zip)} · ${fmtN(z.size / 1048576)} MB</small>
    </button>`).join('') : `<div class="empty">${T('There are no decrypted saves yet. Download yours from the PS5 on the Connect step.')}</div>`;
  return `
    <button class="btn small ghost" data-act="connect">‹ ${esc(T('Back to Connect'))}</button>
    <h1 class="hero-title">${esc(T('Open a zip'))}</h1>
    <p class="lead">${esc(T('Open a decrypted copy of your saves. Savesmith never changes it: every time you save your changes, it makes a new copy.'))}</p>
    <div class="zips">${list}</div>`;
}

function task(key, title, text, meta = '', soon = false) {
  const n = tabCount(key);
  return `<button class="task" data-task="${key}" ${soon ? 'disabled' : ''}>
    ${soon ? `<span class="soon">${esc(T('Coming soon'))}</span>` : ''}
    <span class="ico">${icon(key)}</span>
    <span><h3>${esc(title)}${n ? ` <span class="pill">${esc(nChanges(n))}</span>` : ''}</h3><p>${esc(text)}</p>${meta ? `<div class="meta">${meta}</div>` : ''}</span>
    <svg class="go" viewBox="0 0 24 24" fill="none" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 5 7 7-7 7"/></svg>
  </button>`;
}

function viewDone() {
  setStep(4);
  const r = state.result;
  if (r.library) return viewSend(r);
  return `
    <h1 class="hero-title">${esc(T('Zip ready'))}</h1>
    <p class="lead">${T('Your edited save is in {0}.', `<code>${esc(r.output)}</code>`)}</p>
    <div class="card done-card" style="margin-top:28px">
      <h3>${esc(T('Next step, with GarlicTransfer'))}</h3>
      <ol><li>${esc(T('Encrypt the new zip.'))}</li><li>${esc(T('On the PS5, delete the {0} save you are replacing and close the game.', GAME.short))}</li><li>${T('Send the encrypted save to the PS5 and load {0}.', `<strong>${esc(state.save)}</strong>`)}</li></ol>
      <h3 style="margin-top:18px">${esc(T('Changes made'))}</h3>
      <ul>${r.log.map(l => `<li>${esc(T(l))}</li>`).join('')}</ul>
      <div class="field" style="margin-top:18px"><button class="btn primary" data-act="again">${esc(T('Keep editing'))}</button><button class="btn" data-act="zips">${esc(T('Choose another zip'))}</button></div>
    </div>`;
}

/* ---------- draw */
const viewHtml = () => ({ connect: viewConnect, zips: viewZips, done: viewDone, ...VIEWS })[state.view]();

function draw() {
  const focusId = document.activeElement?.id;
  const caret = document.activeElement?.selectionStart;
  render(viewHtml());
  if (focusId && $('#' + focusId)) { const el = $('#' + focusId); el.focus(); try { el.setSelectionRange(caret, caret); } catch { /* not a text input */ } }
  const tab = $('.tab[aria-selected="true"]');             // in a narrow window the tabs scroll sideways
  if (tab) tab.parentElement.scrollLeft = tab.offsetLeft - tab.parentElement.offsetLeft - 40;
  const n = changeList().length, bar = $('#bar');
  bar.hidden = !n || ['done', 'zips', 'connect'].includes(state.view);
  $('#bar-count').textContent = n === 1 ? T('1 change not saved') : T('{0} changes not saved', n);
  const cur = state.saves.find(s => s.save === state.save);
  $('#bar-target').textContent = cur ? T('Save: {0}', saveLabel(cur)) : '';
  $('#bar-export').disabled = state.busy;
  $('#bar-export').textContent = state.busy ? T('Saving…') : T('Save changes');
}

/* ---------- events of the shared parts; a game's app.js listens to its own */
document.addEventListener('change', async e => {
  if (e.target.id === 'lang') { await I18N.set(e.target.value); draw(); langChanged(); }
});

document.addEventListener('click', async e => {
  const t = e.target.closest('button');
  if (!t || t.closest('dialog')) return;
  const d = t.dataset;
  if (d.zip) return openZip(d.zip);
  if (d.save) return openSave(d.save);
  if (d.task) { state.tab = d.task; state.view = 'editor'; draw(); window.scrollTo(0, 0); return $('#app').focus({ preventScroll: true }); }
  if (d.tab) { state.tab = d.tab; return draw(); }
  if (d.console) return flowAction('/api/ps5/select', { hostId: d.console });
  if (d.choose) return flowAction('/api/ps5/choose', { entryId: +d.choose });
  if (d.lib) return flowAction('/api/ps5/decrypt', { library: d.lib });
  switch (d.act) {
    case 'zips': if (changeList().length && !await ask(T('Discard the changes you haven’t saved?'), T('Discard'))) return; state.view = 'zips'; resetChanges(); return init();
    case 'connect': if (changeList().length && !await ask(T('Discard the changes you haven’t saved?'), T('Discard'))) return; state.view = 'connect'; resetChanges(); return init();
    case 'signin': return flowAction('/api/garlic/signin');
    case 'signout': if (await ask(T('Sign Savesmith out of GarlicSaves?'), T('Sign out'))) await flowAction('/api/garlic/signout'); return;
    case 'discover': return flowAction('/api/ps5/discover', { target: $('#ps5-ip')?.value.trim() || null });
    case 'pair': return flowAction('/api/ps5/pair');
    case 'gt-pairing': return flowAction('/api/ps5/use-gt-pairing');
    case 'download': return flowAction('/api/ps5/download');
    case 'cancel-dl': return flowAction('/api/ps5/cancel');
    case 'deleted': return flowAction('/api/ps5/deleted');
    case 'toggle-log': state.showLog = !state.showLog; return draw();
    case 'send': return flowAction('/api/ps5/send', { zip: state.result.zip });
    case 'tasks': state.view = 'saves'; draw(); return window.scrollTo(0, 0);
    case 'again': state.view = 'saves'; state.result = null; return draw();
  }
});

$('#bar-discard').addEventListener('click', async () => { if (await ask(T('Discard all the changes?'), T('Discard'))) { resetChanges(); draw(); } });
$('#bar-review').addEventListener('click', () => { $('#review-list').innerHTML = changeList().map(l => `<li>${esc(l)}</li>`).join(''); $('#review').showModal(); });
$('#bar-export').addEventListener('click', async () => {
  if (state.busy) return;
  state.busy = true; draw();
  try {
    const made = changeList();
    state.result = await api('/api/export', { zip: state.zip, save: state.save, changes: payload() });
    if ('ownLog' in GAME) state.result.log = made;
    resetChanges(); state.view = 'done';
    state.zips = await api('/api/zips'); state.flow = await api('/api/state');
  } catch (e) { toast(T('Could not save: {0}', e.message)); }
  state.busy = false; draw(); window.scrollTo(0, 0);
});

async function init() {
  try { state.zips = await api('/api/zips'); state.flow = await api('/api/state'); }
  catch (e) { return render(`<p class="error">${T('The server doesn’t answer: {0}. Start {1}.', esc(e.message), '<code>python core/webserver.py</code>')}</p>`); }
  draw();
}

/* ---------- PS5 and GarlicSaves */
async function flowAction(path, body = {}) {
  try { await api(path, body); } catch (e) { toast(e.message); }
  await refresh();
}

let pollTimer = null;
async function refresh() {
  try { state.flow = await api('/api/state'); } catch { return; }
  const t = state.flow.task;
  // a finished download/decrypt opens its zip in the editor once
  if (t && !t.running && t.stage === 'done' && t.result?.zip && t.game?.id === GAME.id && state.openedTask !== t.id && ['download', 'decrypt'].includes(t.kind)) {
    state.openedTask = t.id;
    state.zips = await api('/api/zips');
    const z = state.zips.find(x => x.kind === 'ps5' && t.result.library.replace(/\\/g, '/').endsWith(x.zip.split('/')[0].slice(4)));
    if (z) { toast(T('Saves downloaded and decrypted.')); return openZip(z.zip); }
  }
  // drawing again undoes a text selection, a click halfway or a typed address: only when something changed
  if (['connect', 'done'].includes(state.view) && viewHtml() !== shown) draw();
  const live = (t && t.running) || state.flow.garlic.signin;
  clearTimeout(pollTimer);
  if (live) pollTimer = setTimeout(refresh, 1000);
}

const STAGE_LABEL = { starting: 'Starting', uploading: 'Uploading', queued: 'Queued', running: 'Processing',
  downloading: 'Downloading', downloaded: 'Downloaded', decrypting: 'Decrypting', encrypting: 'Encrypting', sending: 'Sending',
  connecting: 'Connecting', power: 'Power button', reading_list: 'Reading saves', retrying: 'Retrying',
  pairing: 'Pairing', choose: 'Choose the profile', delete_save: 'Delete the save on the PS5', waiting: 'Waiting', searching: 'Searching',
  code: 'Asking for a code', done: 'Done', failed: 'Error' };
const TASK_LABEL = { signin: 'Sign-in', discover: 'Find consoles', pair: 'Pair the PS5', download: 'Download',
  decrypt: 'Decryption', send: 'Send to the PS5' };
// the download stages, in order, for the step strip of a running download ('retrying' shows as 'connecting')
const DL_STEPS = [['connecting', 'Connect'], ['power', 'Button'], ['reading_list', 'List'], ['downloading', 'Download'], ['decrypting', 'Decryption']];
const DL_AT = { starting: 'connecting', retrying: 'connecting', choose: 'reading_list', downloaded: 'downloading', queued: 'decrypting',
  uploading: 'decrypting', running: 'decrypting', waiting: 'decrypting' };
const CANCELLABLE = ['starting', 'connecting', 'retrying', 'power', 'reading_list', 'choose', 'delete_save'];
const POWER_STUCK_AFTER = 90;     // seconds at the power step before the page says what to check
const RESTART_PS5 = 'Restart the PS5 from Control Center › Power › Restart PS5 (if it is off or in rest mode, turn it on with its button).';
const HOME_READY = ['Wait for the home screen, with {0} closed.', GAME.name];
const PRESS_ONE_SECOND = 'When Savesmith asks, press the console’s power button (not the PS button on the controller) for one second and let go. It beeps when you let go; if you hold it, the PS5 turns off.';
const AGAIN = 'Click Download again.';
// what each failure means and how to get past it, by the code core/flows.py gives
const ERRORS = {
  power_closed: { title: 'The PS5 closed the connection at the power button step',
    why: 'The PS5 ended the download while Savesmith waited for its button. It happens when it goes into rest mode or turns off, for example when the button is held down. Until it is on again no retry can reach it, so Savesmith doesn’t try by itself.',
    steps: [RESTART_PS5, HOME_READY, AGAIN, PRESS_ONE_SECOND] },
  power_timeout: { title: 'The wait for the power button ran out',
    why: 'The PS5 waited for its button to be pressed and it didn’t come in time.',
    steps: ['Go back to the PS5 home screen.', AGAIN, PRESS_ONE_SECOND] },
  console_rejected: { title: 'The PS5 turned the transfer down',
    why: 'Most often the pairing belongs to another PS5 user, or the button press didn’t count (result 0x12).',
    steps: ['On the PS5, sign in with the user who has the save and who paired.', HOME_READY, 'Click Download and, as soon as it asks, press the power button for one second.',
      ['If it stays the same: {0}', RESTART_PS5], 'If it still does: pair the PS5 again.'] },
  pairing_rejected: { title: 'The PS5 no longer takes this pairing',
    why: 'The PS5 refused the saved pairing (for example after a reset or a change of user). Savesmith has set it aside.',
    steps: ['Click Pair and, on the PS5, choose “GarlicTransfer Pairing” in Data Transfer.', 'Then click Download again.'] },
  console_changed: { title: 'This PS5 isn’t the one that was paired',
    why: 'The console that answers at that address has another identity.',
    steps: ['Click Find consoles and choose your PS5.', 'If it is another console, pair it.'] },
  console_timeout: { title: 'The PS5 stopped answering',
    why: 'The PS5 didn’t answer in time.',
    steps: ['Go back to the PS5 home screen.', 'Close any other transfer tool on the PC (GarlicTransfer, Save Garage…): only one can use Data Transfer.', AGAIN] },
  key_timeout: { title: 'GarlicSaves took too long to give the keys',
    why: 'The GarlicSaves servers that work out the transfer keys were busy. Savesmith already tried once more. Nothing is wrong with your PS5.',
    steps: ['Wait a minute.', AGAIN] },
  garlic_down: { title: 'GarlicSaves isn’t answering',
    why: 'The transfer keys come from its servers, and they are down or overloaded. Nothing is wrong with your PS5, and your edited copy is safe on this PC, already encrypted.',
    steps: ['Leave the Data Transfer screen on the PS5.', 'Wait a while and send it again. If you had already deleted the save on the PS5, don’t create a new one.'] },
  key_rate_limited: { title: 'GarlicSaves asks to slow down',
    why: 'GarlicSaves takes only so many requests a minute from each sign-in.',
    steps: ['Wait a minute.', AGAIN] },
  key_refused: { title: 'GarlicSaves turned your sign-in down',
    why: 'Savesmith’s sign-in at GarlicSaves expired or was closed (for example by signing in on a fourth installation).',
    steps: ['Sign out and sign in to GarlicSaves again.', AGAIN] },
  not_signed_in: { title: 'Sign in to GarlicSaves first', why: 'The transfer keys come from GarlicSaves.', steps: ['Sign in to GarlicSaves.'] },
  no_save: { title: ['There are no {0} saves on this PS5', GAME.name], why: 'The PS5 lists no save of the game.',
    steps: ['Start the game, save once and go back to the home screen.', AGAIN] },
  no_space: { title: 'There isn’t enough room on the disk', why: 'A download needs about 2 GB free (the PS5’s files, their copy and the decrypted zip).',
    steps: ['Free some space on the Documents drive.', AGAIN] },
  cancelled: { title: 'Cancelled', why: 'You cancelled it. If the PS5 stayed in Data Transfer, leave it from its screen.', steps: [] },
  no_backup: { title: 'The original copy is missing from this PC', why: 'Savesmith sends nothing without the PS5’s copy here. Don’t delete anything on the console.', steps: ['Download the save from the PS5 again and edit it once more.'] },
  download_failed: { title: 'The download didn’t finish', why: 'The details say where it stopped.',
    steps: ['Go back to the PS5 home screen.', AGAIN, ['If it happens again: {0}', RESTART_PS5]] },
};
// a step is a text, or [template, text] for a template with one translated text inside
const stepText = s => (Array.isArray(s) ? T(s[0], T(s[1])) : T(s));

function stepStrip(t) {
  if (t.kind !== 'download' || !t.running) return '';
  const at = DL_STEPS.findIndex(([k]) => k === (DL_AT[t.stage] || t.stage));
  return `<ol class="dl-steps">${DL_STEPS.map(([k, label], i) => `<li class="${i < at ? 'past' : i === at ? 'now' : ''}"${i === at ? ' aria-current="step"' : ''}>${esc(T(label))}</li>`).join('')}</ol>`;
}

function powerStuck(t) {
  if (!(t.running && t.stage === 'power' && t.stageElapsed >= POWER_STUCK_AFTER)) return '';
  return `<div class="callout"><strong>${esc(T('Pressed it and nothing happens?'))}</strong><ol>
    <li>${esc(T('Check that the PS5 is on its home screen, not in rest mode, with the game closed.'))}</li>
    <li>${esc(T('Press the console’s power button once more, for one second, and let go. Don’t hold it.'))}</li>
    <li>${esc(T('Still nothing? Click Cancel, then: {0} Then Download.', T(RESTART_PS5)))}</li>
    <li>${esc(T('If you just reset or set up the PS5: sign in with the user who has the save and pair again.'))}</li></ol></div>`;
}

function errorCard(t) {
  const e = ERRORS[t.code];
  if (!e) return `<p>${esc(T(t.error))}</p>`;
  return `<p><strong>${esc(stepText(e.title))}</strong></p><p>${esc(T(e.why))}</p>
    ${e.steps.length ? `<ol class="fix">${e.steps.map(s => `<li>${esc(stepText(s))}</li>`).join('')}</ol>` : ''}`;
}

const signinLink = g => `<a href="${esc(g.verification_uri)}" target="_blank" rel="noopener noreferrer">${esc(g.verification_uri)}</a>`;

function taskCard() {
  const t = state.flow?.task;
  if (!t) return '';
  if (t.game && t.game.id !== GAME.id) return !t.running ? '' : `<div class="card task-card"><p>${T('Savesmith is busy with {0}. Finish there first.', `<a href="../${esc(t.game.id)}/">${esc(t.game.name)}</a>`)}</p></div>`;
  const pct = t.progress && t.progress.total ? Math.round(100 * t.progress.done / t.progress.total) : null;
  const sign = t.error ? 'bad' : t.running ? 'warn' : 'ok';
  const saves = t.kind === 'download' && t.stage === 'choose' && t.running ? (state.flow.saves || []) : [];
  const signin = t.kind === 'signin' && t.running && state.flow.garlic.signin;
  const message = signin ? T('Open {0} and enter the code {1}', signinLink(signin), `<strong>${esc(signin.user_code)}</strong>`) : esc(T(t.message));
  const canCancel = ['download', 'send'].includes(t.kind) && t.running && CANCELLABLE.includes(t.stage);
  return `<div class="card task-card${t.error ? ' failed' : ''}${t.stage === 'power' ? ' attention' : ''}" aria-live="polite">
    <div class="task-head"><h3>${esc(T(TASK_LABEL[t.kind] || t.kind))}</h3><span class="sign ${sign}">${esc(T(STAGE_LABEL[t.stage] || t.stage))}</span></div>
    ${stepStrip(t)}
    ${t.error ? errorCard(t) : `<p>${message}${t.wait ? ` (${t.wait} s)` : ''}</p>`}
    ${powerStuck(t)}
    ${pct !== null && t.running ? `<div class="track big" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><i style="width:${pct}%"></i></div>
      <small class="label">${esc(T('{0} % · {1} of {2} MB', pct, fmtN(t.progress.done / 1048576), fmtN(t.progress.total / 1048576)))}</small>` : ''}
    ${saves.length ? `<p class="label">${esc(T('Choose now: the PS5 is waiting in Data Transfer.'))}</p><div class="profiles">${saves.map(s => `
      <button class="profile" data-choose="${s.id}"><span class="avatar">${esc((s.userName || '?').slice(0, 1).toUpperCase())}</span>
        <span><strong data-no-i18n>${esc(s.userName)}</strong><small>${esc(s.title)} · ${fmtN(s.size / 1048576)} MB</small></span></button>`).join('')}</div>` : ''}
    ${t.kind === 'send' && t.running && t.stage === 'delete_save' ? `<ol class="fix">
      <li>${esc(T('Close {0} on the PS5.', GAME.name))}</li>
      <li>${esc(T('Delete its save: Settings › Saved Data and Game/App Settings › Saved Data (PS5) › Console Storage › Delete, then choose {0}. The PS5 won’t take the new save while the old one is there.', GAME.name))}</li>
      ${GAME.deleteNote ? `<li><strong>${esc(T(GAME.deleteNote))}</strong></li>` : ''}
      <li>${esc(T('Your original copy is kept on this PC, in the download’s folder (original).'))}</li></ol>
      <button class="btn primary" data-act="deleted">${esc(T('I’ve deleted it: send'))}</button>` : ''}
    ${canCancel ? `<button class="btn ghost small" data-act="cancel-dl">${esc(T('Cancel'))}</button>` : ''}
    ${t.log.length ? `<button class="btn ghost small" data-act="toggle-log">${esc(state.showLog ? T('Hide details') : T('Show details'))}</button>
      ${state.showLog ? `<pre class="log" data-no-i18n>${esc(t.log.join('\n'))}</pre>` : ''}` : ''}
  </div>`;
}

function viewConnect() {
  setStep(1);
  const f = state.flow || { garlic: {}, consoles: [], libraries: [] }, g = f.garlic, c = f.console;
  const busy = f.task?.running;
  const garlic = g.signedIn ? `
      <p>${T('{0} as {1}', `<span class="sign ok">${esc(T('Signed in'))}</span>`, `<strong>${esc(g.username || T('user'))}</strong>`)}</p>
      <button class="btn ghost small" data-act="signout" ${busy ? 'disabled' : ''}>${esc(T('Sign out'))}</button>`
    : g.signin ? `
      <p>${T('Open {0} and enter this code:', signinLink(g.signin))}</p>
      <p class="code">${esc(g.signin.user_code)}</p><p class="label">${esc(T('You type your password only on the GarlicSaves site; Savesmith never sees it.'))}</p>`
    : `<p>${esc(T('GarlicSaves decrypts and encrypts the saves and gives the keys of each transfer. You need a free account.'))}</p>
      <button class="btn primary" data-act="signin" ${busy ? 'disabled' : ''}>${esc(T('Sign in to GarlicSaves'))}</button>
      <p class="label">${esc(T('Each account allows 3 installations (GarlicTransfer, Save Garage, Savesmith…). A fourth one closes the oldest.'))}</p>`;
  const consoles = (f.consoles || []).map(x => `
      <button class="console${c && c.hostId === x.hostId ? ' on' : ''}" data-console="${esc(x.hostId)}" aria-pressed="${!!(c && c.hostId === x.hostId)}">
        <strong data-no-i18n>${esc(x.name)}</strong><small>${esc(x.host)} · firmware ${esc(x.firmware)}</small></button>`).join('');
  const pairing = c ? (f.paired ? `<p><span class="sign ok">${esc(T('Paired'))}</span> ${esc(T('{0} is ready to transfer.', c.name))}</p>`
    : `<p><span class="sign warn">${esc(T('Not paired'))}</span> ${esc(T('This PS5 needs pairing once.'))}</p>
       <div class="field"><button class="btn" data-act="pair" ${!g.signedIn || busy ? 'disabled' : ''}>${esc(T('Pair'))}</button>
       ${f.gtPairing ? `<button class="btn ghost" data-act="gt-pairing" ${busy ? 'disabled' : ''}>${esc(T('Use GarlicTransfer’s pairing'))}</button>` : ''}</div>
       <p class="label">${esc(T('To pair: on the PS5 go to Settings › System › System Software › Data Transfer and choose “GarlicTransfer Pairing”.'))}</p>`) : '';
  const canDownload = g.signedIn && c && f.paired && !busy;
  const libs = (f.libraries || []).map(l => `
      <div class="item"><span><strong data-no-i18n>${esc(l.userName || '?')}</strong> · ${esc(l.console || 'PS5')}<br><small>${esc((l.downloaded || '').replace('T', ' '))}${l.edited.length ? ` · ${esc(T('{0} edited', l.edited.length))}` : ''}</small></span><span></span>
        ${l.zip ? `<button class="btn small" data-zip="ps5:${esc(l.library.split(/[\\/]/).pop())}/decrypted.zip">${esc(T('Open'))}</button>`
                : `<button class="btn small" data-lib="${esc(l.library.split(/[\\/]/).pop())}" ${!g.signedIn || busy ? 'disabled' : ''}>${esc(T('Decrypt'))}</button>`}</div>`).join('');
  return `
    <h1 class="hero-title">${esc(T('Connect your PS5'))}</h1>
    <p class="lead">${esc(T('Savesmith downloads your saves over the PS5’s Data Transfer, decrypts them with GarlicSaves, lets you edit them and sends them back encrypted. No jailbreak.'))}</p>
    ${taskCard()}
    <div class="cols connect">
      <div class="card"><h3>1. GarlicSaves</h3>${garlic}</div>
      <div class="card"><h3>${esc(T('2. Your PS5'))}</h3>
        <p class="label">${esc(T('Turn the PS5 on and connect it to the same network as this computer.'))}</p>
        <div class="field"><button class="btn" data-act="discover" ${busy ? 'disabled' : ''}>${esc(T('Find consoles'))}</button>
          <input class="input small-input" id="ps5-ip" placeholder="${esc(T('PS5 IP address (optional)'))}" aria-label="${esc(T('PS5 IP address'))}" autocomplete="off"></div>
        <div class="consoles">${consoles || `<p class="label">${esc(T('No console found yet.'))}</p>`}</div>
        ${pairing}
      </div>
    </div>
    <div class="feature" style="margin-top:20px">
      <div><h3>${esc(T('3. Download saves'))}</h3><p>${esc(T('First: save in the game, close it and leave the PS5 on its home screen. Savesmith downloads the {0} saves (about {1} MB) and decrypts them; it takes a few minutes. During the download it asks you to press the console’s power button for one second.', GAME.short, GAME.mb))}</p></div>
      <button class="btn primary" data-act="download" ${canDownload ? '' : 'disabled'}>${esc(T('Download'))}</button>
    </div>
    ${libs ? `<h2 class="section-title">${esc(T('Earlier downloads'))}</h2><div class="list">${libs}</div>` : ''}
    <p style="margin-top:28px"><button class="btn ghost" data-act="zips">${esc(T('Open a decrypted zip by hand'))}</button></p>`;
}

function viewSend(r) {
  const t = state.flow?.task;
  return `
    <h1 class="hero-title">${esc(T('Changes saved'))}</h1>
    <p class="lead">${esc(T('Now Savesmith encrypts the save with GarlicSaves and sends it to your PS5.'))}</p>
    ${t && (t.kind === 'send' || t.running) ? taskCard() : ''}
    <div class="card done-card" style="margin-top:20px">
      <h3>${esc(T('How the send-back goes'))}</h3>
      <ol><li>${esc(T('Savesmith encrypts the save with GarlicSaves. Don’t delete anything on the PS5 yet.'))}</li>
        <li>${esc(T('Once it is encrypted, Savesmith asks you to delete the {0} save on the PS5 (the console only takes the new one when the old one is gone). Your original copy stays on this PC.', GAME.short))}</li>
        <li>${esc(T('Then, on the PS5, open Settings › System › System Software › Data Transfer and choose “Savesmith”. Don’t press the power button: Savesmith does it by itself.'))}</li></ol>
      <h3 style="margin-top:18px">${esc(T('Changes'))}</h3><ul>${r.log.map(l => `<li>${esc(T(l))}</li>`).join('')}</ul>
      <div class="field" style="margin-top:18px">
        <button class="btn primary" data-act="send" ${t && t.running ? 'disabled' : ''}>${esc(T('Encrypt and send to the PS5'))}</button>
        <button class="btn" data-act="again">${esc(T('Keep editing'))}</button></div>
    </div>`;
}

/* ---------- start: the language first, then the page */
async function start() {
  const sel = $('#lang');
  const code = I18N.chosen();
  sel.innerHTML = I18N.LANGS.map(([c, name]) => `<option value="${c}" lang="${c}"${c === code ? ' selected' : ''}>${name}</option>`).join('');
  await I18N.use(code);
  init();
}
