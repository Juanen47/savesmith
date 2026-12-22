'use strict';
/* Savesmith: front end for tools/webui.py. No dependencies, all state in memory. Written in English; T() (i18n.js)
   gives each text in the chosen language. */

const $ = (s, el = document) => el.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmtN = (n, max = 0) => Number(n).toLocaleString(I18N.locale, { minimumFractionDigits: 0, maximumFractionDigits: max });
const fmtG = n => fmtN(n, 1);
const MAX = 30;

// a number typed in the page's language: "7.777,8" in Spanish, "7,777.8" in English
function parseNumber(text) {
  const t = String(text).trim();
  const plain = I18N.lang === 'es' ? t.replace(/\./g, '').replace(',', '.') : t.replace(/,/g, '');
  return parseFloat(plain);
}

const ICONS = {
  money: '<circle cx="12" cy="12" r="8"/><path d="M12 7v10M9.5 9.5h3.8a1.7 1.7 0 0 1 0 3.4h-2.6a1.7 1.7 0 0 0 0 3.4h3.8"/>',
  skills: '<path d="M4 20 20 4M14 4h6v6M7 13l4 4M5 15l4 4"/>',
  attrs: '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.4 6.7 19.4l1.2-6L3.4 9.3l6-.7z"/>',
  items: '<path d="M4 8h16v12H4zM9 8V5h6v3M4 13h16"/>',
  perks: '<path d="M12 3c3 3 6 3 8 3 0 8-3 13-8 15-5-2-8-7-8-15 2 0 5 0 8-3z"/>',
  vitals: '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',
  map: '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14"/>',
  recipes: '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M7.5 14h9"/>',
  trophies: '<path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8"/>',
};
const icon = k => `<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[k]}</svg>`;

const state = {
  zips: [], zip: null, saves: [], save: null, model: null,
  view: 'connect', tab: 'money', result: null, busy: false, flow: null, showLog: false, openedTask: null,
  changes: { groschen: null, skills: {}, attributes: {}, perkPoints: {}, attrPerkPoints: {}, vitals: {}, carryBonus: null, recipes: [], addItems: [], repair: false, fastTravel: false, revealMap: false, combos: false, trophies: [] },
  info: null, infoData: {},
  catalog: { q: '', cat: '', items: [], total: 0, available: true },
};

async function api(path, body) {
  const opt = body ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-KCD2': '1' }, body: JSON.stringify(body) } : {};
  const r = await fetch(path, opt);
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

/* ---------- changes */
function changeList() {
  const c = state.changes, m = state.model, out = [];
  if (!m) return out;
  if (c.groschen !== null && c.groschen !== m.groschen) out.push(`Groschen: ${fmtG(m.groschen)} → ${fmtG(c.groschen)}`);
  for (const s of m.skills) if (c.skills[s.name] !== undefined && c.skills[s.name] !== s.level) out.push(T('{0}: level {1} → {2}', T(s.label), s.level, c.skills[s.name]));
  for (const a of m.attributes) if (c.attributes[a.name] !== undefined && c.attributes[a.name] !== a.level) out.push(T('{0}: level {1} → {2}', T(a.label), a.level, c.attributes[a.name]));
  for (const s of m.skills) if (ppChanged(s.name)) out.push(T('{0}: perk points {1} → {2}', T(s.label), pp(s.name, true), pp(s.name)));
  for (const a of ppAttrs(m)) if (ppChanged(a.name, 'attr')) out.push(T('{0}: perk points {1} → {2}', T(a.label), pp(a.name, true, 'attr'), pp(a.name, false, 'attr')));
  for (const [k, v] of Object.entries(c.vitals)) out.push(T('{0}: {1} → {2}', T(VITAL_LABEL[k]), fmtN(m.vitals[k], 1), fmtN(v, 1)));
  if (c.carryBonus !== null) out.push(c.carryBonus ? T('Carry weight to the maximum ({0})', m.carryLimit) : T('Carry weight back to normal'));
  for (const k of c.recipes) out.push(T('Unlock every {0} recipe', T(RECIPE_LABEL[k])));
  for (const i of c.addItems) out.push(T('Add {0}', IN(i.name) + (i.amount && !i.single ? ' ×' + i.amount : '')));
  if (c.repair) out.push(T('Repair and clean the equipment you wear'));
  if (c.combos) out.push(T('Learn every combo'));
  if (c.fastTravel) out.push(T('Discover every place on the map'));
  if (c.revealMap) out.push(T('Clear the fog on the map'));
  for (const id of c.trophies) { const t = (m.trophies || []).find(x => x.id === id); if (t) out.push(T('Prepare the trophy {0}', T(t.name))); }
  return out;
}
function tabCount(tab) {
  const c = state.changes, m = state.model;
  if (!m) return 0;
  if (tab === 'money') return c.groschen !== null && c.groschen !== m.groschen ? 1 : 0;
  if (tab === 'skills') return m.skills.filter(s => c.skills[s.name] !== undefined && c.skills[s.name] !== s.level).length;
  if (tab === 'attrs') return m.attributes.filter(a => c.attributes[a.name] !== undefined && c.attributes[a.name] !== a.level).length;
  if (tab === 'map') return (c.fastTravel ? 1 : 0) + (c.revealMap ? 1 : 0);
  if (tab === 'items') return c.addItems.length + (c.repair ? 1 : 0);
  if (tab === 'vitals') return Object.keys(c.vitals).length + (c.carryBonus !== null ? 1 : 0);
  if (tab === 'recipes') return c.recipes.length;
  if (tab === 'trophies') return c.trophies.length;
  if (tab === 'perks') return m.skills.filter(s => ppChanged(s.name)).length + ppAttrs(m).filter(a => ppChanged(a.name, 'attr')).length + (c.combos ? 1 : 0);
  return 0;
}
function resetChanges() { state.changes = { groschen: null, skills: {}, attributes: {}, perkPoints: {}, attrPerkPoints: {}, vitals: {}, carryBonus: null, recipes: [], addItems: [], repair: false, fastTravel: false, revealMap: false, combos: false, trophies: [] }; }
function payload() {
  const c = state.changes, m = state.model, p = { skills: {}, attributes: {}, addItems: c.addItems.map(i => ({ cls: i.cls, amount: i.single ? null : (i.amount || null) })) };
  if (c.groschen !== null && c.groschen !== m.groschen) p.groschen = c.groschen;
  for (const s of m.skills) if (c.skills[s.name] !== undefined && c.skills[s.name] !== s.level) p.skills[s.name] = c.skills[s.name];
  for (const a of m.attributes) if (c.attributes[a.name] !== undefined && c.attributes[a.name] !== a.level) p.attributes[a.name] = c.attributes[a.name];
  p.perkPoints = {};
  for (const s of m.skills) if (ppChanged(s.name)) p.perkPoints[s.name] = pp(s.name);
  p.vitals = { ...c.vitals };
  p.carryBonus = c.carryBonus;
  p.unlockRecipes = [...c.recipes];
  p.trophies = [...c.trophies];
  p.repairEquipped = !!c.repair;
  p.fastTravel = !!c.fastTravel;
  p.combos = !!c.combos;
  p.revealMap = !!c.revealMap;
  p.attrPerkPoints = {};
  for (const a of ppAttrs(m)) if (ppChanged(a.name, 'attr')) p.attrPerkPoints[a.name] = pp(a.name, false, 'attr');
  return p;
}
// unspent perk points of a skill: as saved (`saved`) or with the pending change
// kind 'skill' or 'attr': skills and attributes each keep their own unspent points
const PPK = { skill: ['perkPoints', 'perkPoints'], attr: ['attrPerkPoints', 'attrPerkPoints'] };
const ppSaved = (name, kind = 'skill') => state.model[PPK[kind][0]]?.[name] ?? 0;
const pp = (name, saved = false, kind = 'skill') => (saved ? undefined : state.changes[PPK[kind][1]][name]) ?? ppSaved(name, kind);
const ppChanged = (name, kind = 'skill') => state.changes[PPK[kind][1]][name] !== undefined && state.changes[PPK[kind][1]][name] !== ppSaved(name, kind);
function setPP(name, v, kind = 'skill') {
  const ch = state.changes[PPK[kind][1]];
  const n = Math.max(0, Math.min(state.model.perkPointsMax || 65535, Math.round(v) || 0));
  if (n === ppSaved(name, kind)) delete ch[name]; else ch[name] = n;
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
function render(html) { $('#app').innerHTML = html; }

const ZIP_KIND = { file: 'Decrypted', edited: 'Edited', ps5: 'PS5 download', 'ps5-edited': 'Edited (PS5)' };

function viewZips() {
  setStep(1);
  const list = state.zips.length ? state.zips.map(z => `
    <button class="zip" data-zip="${esc(z.zip)}">
      <strong>${esc(z.name)}</strong>
      <span class="pill">${esc(T(ZIP_KIND[z.kind] || 'Zip'))}</span>
      <small>${esc(z.zip)} · ${fmtN(z.size / 1048576)} MB</small>
    </button>`).join('') : `<div class="empty">${T('There is no save zip in the project folder. Download your saves from the PS5 on the Connect step, or leave a zip decrypted with GarlicTransfer next to <code>tools/</code>.')}</div>`;
  return `
    <button class="btn small ghost" data-act="connect">‹ ${esc(T('Back to Connect'))}</button>
    <h1 class="hero-title">${esc(T('Open a zip'))}</h1>
    <p class="lead">${esc(T('Open a zip of saves decrypted with GarlicTransfer. Savesmith never changes it: every save makes a new zip.'))}</p>
    <div class="zips">${list}</div>`;
}

function saveCard(s, i) {
  return `<button class="save-card" data-save="${esc(s.save)}" aria-pressed="${s.save === state.save}">
    <span class="pill${i === 0 ? ' newest' : ''}">${esc(T(s.type))} ${esc(s.id ?? '')}</span>
    <span class="place" data-no-i18n>${esc(s.region || s.save)}</span>
    <small>${esc(s.when)}${s.hours ? ` · ${fmtN(s.hours, 1)} h` : ''}</small>
  </button>`;
}

function viewSaves() {
  setStep(state.model ? 3 : 2);
  const cur = state.saves.find(s => s.save === state.save);
  const m = state.model;
  const head = cur ? `
    <div class="eyebrow"><span class="pill">${esc(T(cur.type))} ${esc(cur.id ?? '')}</span><span>${esc(T('Saved on {0}', cur.when))}</span>
      <button class="btn small ghost" data-act="zips">${esc(T('Change zip'))}</button></div>
    <h1 class="hero-title">${esc(cur.region || cur.save)}</h1>
    <p class="lead">${m ? (cur.hours
      ? T('Purse: {0}, {1} items in the inventory, {2} hours played.', `<span class="money">${fmtG(m.groschen)} groschen</span>`, m.items.length, fmtN(cur.hours, 1))
      : T('Purse: {0}, {1} items in the inventory.', `<span class="money">${fmtG(m.groschen)} groschen</span>`, m.items.length))
      : esc(T('Opening the save…'))}</p>` : `<h1 class="hero-title">${esc(T('No saves'))}</h1>`;
  const tasks = m ? `
    <h2 class="section-title">${esc(T('What do you want to change?'))}</h2>
    <div class="feature">
      <div><h3>${esc(T('Henry, living large'))}</h3>
        <p>${esc(T('Every skill to level 30 and a full purse. Skills at the maximum are tested on a PS5.'))}</p></div>
      <button class="btn primary" data-act="powerful">${esc(T('Apply'))}</button>
    </div>
    <div class="tasks">
      ${task('money', T('Money'), T('The groschen in your purse.'), T('Now {0}', `<span class="money">${fmtG(m.groschen)}</span>`))}
      ${task('skills', T('Skills'), T('The 15 skills of the Skills and Combat tabs, up to level 30.'))}
      ${task('attrs', T('Attributes'), T('Strength, agility, vitality and speech. More strength, more you can carry.'))}
      ${task('items', T('Items'), T('Add items by category and repair what you wear.'), T('{0} in the inventory', m.items.length))}
      ${task('perks', T('Perk points'), T('Points to spend on perks, skill by skill and attribute by attribute, as many as you like.'), ppTotal(m) ? T('{0} not spent', ppTotal(m)) : '')}
      ${task('vitals', T('Vitals'), T('Health, stamina, nourishment and energy, up to their maximum.'))}
      ${task('map', T('Map'), T('Fast travel to every place and clear the fog.'), T('{0} of {1} places', m.map.discovered, m.map.places))}
      ${task('recipes', T('Recipes'), T('Learn every blacksmithing recipe and get the alchemy recipe papers.'))}
      ${task('trophies', T('Trophies'), T('Leave trophies one step away: the counters and the items they need.'))}
    </div>` : `<p class="loading">${esc(T('Reading the save (takes a few seconds)…'))}</p>`;
  return `${head}<div class="strip" role="group" aria-label="${esc(T('Saves in the zip'))}">${state.saves.map(saveCard).join('')}</div>${tasks}`;
}

const ppTotal = m => [...Object.values(m.perkPoints || {}), ...Object.values(m.attrPerkPoints || {})].reduce((a, b) => a + b, 0);

function task(key, title, text, meta = '', soon = false) {
  const n = tabCount(key);
  return `<button class="task" data-task="${key}" ${soon ? 'disabled' : ''}>
    ${soon ? `<span class="soon">${esc(T('Coming soon'))}</span>` : ''}
    <span class="ico">${icon(key)}</span>
    <span><h3>${esc(title)}${n ? ` <span class="pill">${esc(nChanges(n))}</span>` : ''}</h3><p>${esc(text)}</p>${meta ? `<div class="meta">${meta}</div>` : ''}</span>
    <svg class="go" viewBox="0 0 24 24" fill="none" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 5 7 7-7 7"/></svg>
  </button>`;
}

const TABS = [['money', 'Money'], ['skills', 'Skills'], ['attrs', 'Attributes'], ['perks', 'Perk points'], ['vitals', 'Vitals'], ['recipes', 'Recipes'], ['map', 'Map'], ['items', 'Items'], ['trophies', 'Trophies']];

function viewEditor() {
  setStep(3);
  const cur = state.saves.find(s => s.save === state.save);
  const tabs = TABS.map(([k, l]) => {
    const n = tabCount(k);
    return `<button class="tab" role="tab" data-tab="${k}" aria-selected="${state.tab === k}">${icon(k).replace('<svg', '<svg width="18" height="18" stroke="currentColor"')}${esc(T(l))}${n ? `<span class="count">${n}</span>` : ''}</button>`;
  }).join('');
  const panel = { money: panelMoney, skills: panelSkills, attrs: panelAttrs, perks: panelPerks, vitals: panelVitals, recipes: panelRecipes, map: panelMap, items: panelItems, trophies: panelTrophies }[state.tab]();
  return `
    <div class="crumbs"><button class="btn small ghost back" data-act="tasks">‹ ${esc(T('All tasks'))}</button>
      <span class="pill">${esc(T(cur?.type))} ${esc(cur?.id ?? '')}</span><strong>${esc(cur?.region)}</strong><span>${esc(cur?.when)}</span></div>
    <div class="tabs" role="tablist">${tabs}</div>
    ${panel}`;
}

const tested = () => `<span class="sign ok">${esc(T('Tested on PS5'))}</span>`;

function panelMoney() {
  const m = state.model, v = state.changes.groschen ?? m.groschen, changed = state.changes.groschen !== null && state.changes.groschen !== m.groschen;
  return `
    <div class="panel-head"><h2>${esc(T('Money'))}</h2>${tested()}</div>
    <p class="panel-intro">${esc(T('Change the groschen you carry. The game keeps tenths of a groschen; you can use one decimal.'))}</p>
    <div class="purse">
      <div class="coin"><small>${esc(T('In the purse'))}</small><span class="big">${fmtG(v)}</span><small>groschen</small></div>
      <div class="card${changed ? ' changed' : ''}">
        <div class="label">${T('In the save now: {0}', `<span class="money">${fmtG(m.groschen)}</span>`)}</div>
        <div class="field">
          <label class="label" for="g-in" style="width:100%">${esc(T('Amount in groschen'))}</label>
          <input class="input" id="g-in" inputmode="decimal" value="${esc(fmtG(v))}" autocomplete="off">
          <button class="btn small" data-g="1000">+${fmtN(1000)}</button>
          <button class="btn small" data-g="10000">+${fmtN(10000)}</button>
          <button class="btn small" data-gset="100000">${fmtN(100000)}</button>
        </div>
        ${changed ? `<p class="was">${esc(T('Changed. Save your changes to keep it.'))}</p>` : ''}
      </div>
    </div>
    <div class="note"><strong>${esc(T('Good to know'))}</strong><ul>
      <li><span class="sign ok"></span><span>${esc(T('77,777 tenths showed on the PS5 as 7,777.8 groschen: the game rounds when it shows them.'))}</span></li>
      <li><span class="sign warn"></span><span>${esc(T('With several stacks of groschen, the change goes to the biggest one.'))}</span></li>
    </ul></div>`;
}

function levelRows(list, kind) {
  const ch = kind === 'skill' ? state.changes.skills : state.changes.attributes;
  return list.map(s => {
    const lvl = ch[s.name] ?? s.level, changed = ch[s.name] !== undefined && ch[s.name] !== s.level, label = T(s.label);
    return `<div class="row${changed ? ' changed' : ''}">
      <span class="name">${esc(label)}<small>${changed ? esc(T('level {0} now', s.level)) + ' · ' : ''}${s.xp == null ? esc(T('no experience yet')) : `${fmtN(s.xp)} xp`}</small></span>
      <span class="track" aria-hidden="true"><i style="width:${(lvl / MAX) * 100}%"></i><b style="width:${(Math.min(lvl, s.level) / MAX) * 100}%"></b></span>
      <span class="stepper" role="group" aria-label="${esc(T('{0} level', label))}">
        <button data-lvl="${kind}:${esc(s.name)}:-1" aria-label="${esc(T('Lower'))}">−</button>
        <output class="${lvl > s.level ? 'up' : ''}" aria-live="polite">${lvl}</output>
        <button data-lvl="${kind}:${esc(s.name)}:1" aria-label="${esc(T('Raise'))}">+</button>
        <button data-lvlset="${kind}:${esc(s.name)}:${MAX}" class="btn small max" aria-label="${esc(T('Highest level'))}">${esc(T('Max'))}</button>
      </span></div>`;
  }).join('');
}

function panelSkills() {
  const m = state.model;
  return `
    <div class="panel-head"><h2>${esc(T('Skills'))}</h2>${tested()}</div>
    <p class="panel-intro">${esc(T('The game keeps experience and works out the level when it loads. Savesmith writes the experience of the level you choose. Levels raised this way give no perk points.'))}</p>
    <div class="levels-actions"><button class="btn" data-act="max-skills">${esc(T('All to 30'))}</button><button class="btn ghost" data-act="reset-skills">${esc(T('Undo'))}</button></div>
    <h3 class="group-title">${esc(T('Skills'))}</h3><div class="rows">${levelRows(m.skills.filter(s => !s.combat), 'skill')}</div>
    <h3 class="group-title">${esc(T('Combat'))}</h3><div class="rows">${levelRows(m.skills.filter(s => s.combat), 'skill')}</div>`;
}

function panelAttrs() {
  const m = state.model;
  return `
    <div class="panel-head"><h2>${esc(T('Attributes'))}</h2><span class="sign warn">${esc(T('Untested above 28'))}</span></div>
    <p class="panel-intro">${esc(T('Up to level 28 is measured on a PS5. 29 and 30 are an estimate until test03 is checked. Strength raises how much you can carry, about 9 per level. Your main level isn’t stored in the save: the game works it out from your attributes, so raising them raises it.'))}</p>
    <p class="label">${esc(T('Each level you raise here also adds its perk point, as if you had levelled up playing. Untested on PS5.'))}</p>
    <div class="levels-actions"><button class="btn" data-act="max-attrs">${esc(T('All to 30'))}</button><button class="btn ghost" data-act="reset-attrs">${esc(T('Undo'))}</button></div>
    <div class="rows">${levelRows(m.attributes, 'attr')}</div>`;
}

const ppAttrs = m => [...m.attributes, { name: 'main_level', label: 'Main level' }];

function ppRows(list, kind = 'skill') {
  return list.map(s => {
    const v = pp(s.name, false, kind), was = ppSaved(s.name, kind), changed = ppChanged(s.name, kind), label = T(s.label), key = `${kind}:${esc(s.name)}`;
    return `<div class="row${changed ? ' changed' : ''}">
      <span class="name">${esc(label)}<small>${changed ? esc(T('{0} in the save', was)) : esc(T('{0} not spent', was))}</small></span>
      <span></span>
      <span class="stepper" role="group" aria-label="${esc(T('{0} perk points', label))}">
        <button data-pp="${key}:-1" aria-label="${esc(T('Lower'))}">−</button>
        <input class="input qty" type="number" min="0" max="${state.model.perkPointsMax || 65535}" value="${v}" data-ppin="${key}" aria-label="${esc(T('{0} perk points', label))}">
        <button data-pp="${key}:1" aria-label="${esc(T('Raise'))}">+</button>
        <button data-pp="${key}:10" class="btn small max">+10</button>
      </span></div>`;
  }).join('');
}

function panelPerks() {
  const m = state.model;
  return `
    <div class="panel-head"><h2>${esc(T('Perk points'))}</h2>${tested()}</div>
    <p class="panel-intro">${esc(T('Each skill has its own perk points: the ones you haven’t spent yet in its tree. Give each skill as many as you like and spend them in the game. Found by comparing a save before and after spending one point.'))}</p>
    <div class="levels-actions"><button class="btn" data-act="pp-10">${esc(T('10 for every skill'))}</button><button class="btn ghost" data-act="reset-pp">${esc(T('Undo'))}</button></div>
    <h3 class="group-title">${esc(T('Skills'))}</h3><div class="rows">${ppRows(m.skills.filter(s => !s.combat))}</div>
    <h3 class="group-title">${esc(T('Combat'))}</h3><div class="rows">${ppRows(m.skills.filter(s => s.combat))}</div>
    <h3 class="group-title">${esc(T('Attributes'))}</h3>
    <p class="panel-intro">${esc(T('Strength, agility, vitality and speech have perk trees of their own; their points and the main level’s worked on a PS5.'))}</p>
    <div class="rows">${ppRows(ppAttrs(m), 'attr')}</div>
    ${m.tables ? '' : `<div style="margin-top:24px">${tablesCard()}</div>`}
    <div class="card" style="margin-top:24px"${m.tables ? '' : ' hidden'}>
      <h3>${esc(T('Combos'))} ${tested()}</h3>
      <p class="label">${esc(T('{0} of {1} combos learnt.', state.changes.combos ? m.combos.total : m.combos.learnt, m.combos.total))}</p>
      <p class="label">${esc(T('The sequences of strikes masters teach, for every weapon and bare hands. They are stored like perks; all of them at once worked on a PS5.'))}</p>
      <button class="btn${state.changes.combos ? ' primary' : ''}" data-act="combos" aria-pressed="${state.changes.combos}" ${m.combos.learnt < m.combos.total || state.changes.combos ? '' : 'disabled'}>${esc(state.changes.combos ? T('Will be learnt') : T('Learn all'))}</button>
    </div>`;
}

const VITAL_LABEL = { health: 'Health', stamina: 'Stamina', nourishment: 'Nourishment', energy: 'Energy',
  unknown_4: 'Unknown value 5', unknown_5: 'Unknown value 6' };
const VITALS_SHOWN = ['health', 'stamina', 'nourishment', 'energy'];
// "Full" is what the game itself allows; "God mode" goes past it (nourishment stays at 100: above it the game counts overeating)
const VITALS_FULL = { health: 100, stamina: 200, nourishment: 100, energy: 100 };
// what the game keeps when it loads (21 Dec 2026 test): above this it cuts the value back
const VITALS_CAP = { health: 100, stamina: 1000, nourishment: 150, energy: 100 };
const vital = k => state.changes.vitals[k] ?? state.model.vitals[k];
function setVital(k, v) {
  const n = Math.max(0, Math.min(VITALS_CAP[k] ?? 100000, Math.round(v * 10) / 10));
  if (Math.abs(n - state.model.vitals[k]) < 0.05) delete state.changes.vitals[k]; else state.changes.vitals[k] = n;
}

function panelVitals() {
  const m = state.model, carryOn = (state.changes.carryBonus ?? m.carryBonus) > 0;
  const rows = Object.keys(m.vitals).map(k => {
    const changed = state.changes.vitals[k] !== undefined, guess = !VITALS_SHOWN.includes(k);
    return `<div class="row${changed ? ' changed' : ''}">
      <span class="name">${esc(T(VITAL_LABEL[k]))}<small>${esc(T('{0} in the save', fmtN(m.vitals[k], 1)))}</small></span><span></span>
      <span class="stepper"><input class="input qty" inputmode="decimal" value="${esc(fmtN(vital(k), 1))}" data-vital="${k}" aria-label="${esc(T(VITAL_LABEL[k]))}"${guess ? ' disabled' : ''}></span></div>`;
  }).join('');
  return `
    <div class="panel-head"><h2>${esc(T('Vitals'))}</h2>${tested()}</div>
    <p class="panel-intro">${esc(T('The save keeps six values with your current vitals. Fill up puts them at their maximum.'))}</p>
    <div class="levels-actions"><button class="btn" data-act="vitals-full">${esc(T('Fill up'))}</button>
<button class="btn ghost" data-act="reset-vitals">${esc(T('Undo'))}</button></div>
    <div class="rows">${rows}</div>
    <div class="card${state.changes.carryBonus !== null ? ' changed' : ''}" style="margin-top:20px">
      <h3>${esc(T('Carry weight'))}</h3>
      <p class="label">${esc(T('The game works out the limit from Strength and never goes above {0}. Savesmith adds one of the game’s own effects, which takes it straight to that maximum.', m.carryLimit))}</p>
      <div class="field"><button class="btn${carryOn ? ' primary' : ''}" data-act="carry" aria-pressed="${carryOn}">${esc(carryOn ? T('At the maximum ({0})', m.carryLimit) : T('Raise it to the maximum ({0})', m.carryLimit))}</button></div>
    </div>
    <div class="note"><strong>${esc(T('Good to know'))}</strong><ul>
      <li><span class="sign warn"></span><span>${esc(T('Tested on a PS5: the game takes vitals up to their maximum (100; nourishment up to 150) and cuts back anything above it when it loads. Values beyond the game don’t stick.'))}</span></li>
      <li><span class="sign warn"></span><span>${esc(T('The maximum stamina comes from vitality. Raising vitality is the lasting way to have more.'))}</span></li>
    </ul></div>`;
}

const RECIPE_LABEL = { blacksmithing: 'blacksmithing', alchemy: 'alchemy' };

function panelRecipes() {
  const m = state.model, x = (m.recipes || {}).blacksmithing || { total: 0, unlocked: 0 }, on = state.changes.recipes.includes('blacksmithing');
  const papers = m.recipePapers || [], add = state.changes.addItems;
  const queued = papers.filter(p => add.some(i => i.cls === p.cls)).length;
  return `
    <div class="panel-head"><h2>${esc(T('Recipes'))}</h2>${tested()}</div>
    <p class="panel-intro">${esc(T('Blacksmithing recipes go straight into the save, as if you had learnt them. Alchemy recipes go in as the recipe papers: you read them in the game and it learns them its own way.'))}</p>
    ${x.total ? '' : `<p class="error">${esc(T('There is no local recipe table (data/perks.csv).'))}</p>`}
    <div class="rows"><div class="row${on ? ' changed' : ''}">
      <span class="name">${esc(T('Blacksmithing'))}<small>${esc(T('{0} of {1} known', x.unlocked, x.total))}</small></span><span></span>
      <span class="stepper"><button class="btn small${on ? ' primary' : ''}" data-recipes="blacksmithing" aria-pressed="${on}" ${x.total && x.unlocked < x.total || on ? '' : 'disabled'}>${esc(on ? T('Will be unlocked') : T('Unlock all'))}</button></span></div></div>
    <div class="card" style="margin-top:24px">
      <h3>${esc(T('Alchemy: the recipe papers ({0})', papers.length))}</h3>
      <p class="label">${esc(T('The papers you don’t carry yet. Once in the game, open them from the inventory (documents) and read each one: that adds it to the alchemy book.'))}</p>
      <p class="label" data-no-i18n>${esc(papers.map(p => p.name).join(', '))}</p>
      <div class="field" style="margin-top:12px"><button class="btn${queued && queued === papers.length ? ' primary' : ''}" data-act="recipe-papers" ${papers.length ? '' : 'disabled'}>${esc(queued && queued === papers.length ? T('Will be added') : T('Add the recipe papers ({0})', papers.length))}</button></div>
    </div>
    <div class="note"><strong>${esc(T('Good to know'))}</strong><ul>
      <li><span class="sign warn"></span><span>${esc(T('Alchemy recipes written straight into the save don’t show in the game, and one of them crashed it, so Savesmith doesn’t do it.'))}</span></li>
      <li><span class="sign warn"></span><span>${esc(T('What each recipe needs (materials, tools) is in the game’s tables, not in the save: it can’t be made free from here. The alchemist’s and blacksmith’s kits, in Items, are the closest thing.'))}</span></li>
      <li><span class="sign warn"></span><span>${esc(T('The blacksmithing list includes recipes that quests teach you. Learning them early didn’t stop the game from loading.'))}</span></li>
    </ul></div>`;
}

function panelTrophies() {
  const m = state.model, list = m.trophies || [], on = state.changes.trophies, st = m.stats || {};
  const card = t => {
    const sel = on.includes(t.id);
    const counters = Object.entries(t.stats).filter(([k]) => k in st).map(([k, v]) => `<span data-no-i18n>${esc(k)}</span> ${esc(fmtN(st[k]))}${(t.exact ? st[k] !== v : st[k] < v) ? ' → ' + esc(fmtN(v)) : ' ✓'}`);
    return `<div class="card${sel ? ' changed' : ''}" style="margin-bottom:16px">
      <h3 data-no-i18n>${esc(t.name)}</h3>
      ${t.onLoad ? `<p><span class="sign ok">${esc(T('Pops when you load the save (tested on PS5)'))}</span></p>` : ''}
      <p class="label">${esc(T(t.onLoad ? 'If any is still missing:' : 'In the game:'))} ${esc(T(t.todo))}</p>
      ${counters.length ? `<p class="label">${counters.join('<br>')}</p>` : ''}
      ${t.items.length ? `<p class="label">${esc(T('Adds'))}: <span data-no-i18n>${esc(t.items.map(i => IN(i.name) + (i.amount ? ' ×' + i.amount : '')).join(', '))}</span></p>` : ''}
      <div class="field" style="margin-top:8px"><button class="btn small${sel ? ' primary' : ''}" data-trophy="${esc(t.id)}" aria-pressed="${sel}">${esc(sel ? T('Will be prepared') : T('Prepare'))}</button></div>
    </div>`;
  };
  return `
    <div class="panel-head"><h2>${esc(T('Trophies'))}</h2><span class="sign warn">${esc(T('Partly tested on PS5'))}</span></div>
    <p class="panel-intro">${esc(T('The PS5 doesn’t let a save award trophies: the game gives each one when its condition is met. Savesmith leaves some of them one step away, setting the game’s counters just below the goal or adding the items they need. Then you do the last step in the game.'))}</p>
    <div class="field" style="margin-bottom:16px"><button class="btn" data-act="all-trophies">${esc(T('Prepare them all'))}</button></div>
    ${list.map(card).join('')}
    <div class="note"><strong>${esc(T('Good to know'))}</strong><ul>
      <li><span class="sign warn"></span><span>${esc(T('Story trophies (missions, choices, the ending) can’t be prepared from the save.'))}</span></li>
      <li><span class="sign warn"></span><span>${esc(T('Counters are only raised, except for Lent, which needs them at zero. Only the ones the save already has are changed.'))}</span></li>
    </ul></div>`;
}

function toggleTrophy(id, force) {
  const m = state.model, t = (m.trophies || []).find(x => x.id === id), l = state.changes.trophies, add = state.changes.addItems;
  if (!t) return;
  const i = l.indexOf(id), want = force ?? i < 0;
  if (want && i < 0) {
    l.push(id);
    for (const it of t.items) if (!add.some(x => x.cls === it.cls)) add.push({ cls: it.cls, name: it.name, amount: it.amount || 1, single: !it.amount });
  } else if (!want && i >= 0) {
    l.splice(i, 1);
    for (const it of t.items) { const j = add.findIndex(x => x.cls === it.cls); if (j >= 0) add.splice(j, 1); }
  }
}

const REGION_LABEL = { trosecko: 'Trosky', kutnohorsko: 'Kuttenberg' };
function panelMap() {
  const m = state.model.map, c = state.changes;
  const regions = Object.entries(m.explored).map(([k, v]) => `<div class="item"><span>${esc(T(REGION_LABEL[k] || k))}</span>
      <small>${esc(c.revealMap ? '100 %' : Math.round(v * 100) + ' %')}</small><span></span></div>`).join('');
  return `
    <div class="panel-head"><h2>${esc(T('Map'))}</h2>${tested()}</div>
    <p class="panel-intro">${esc(T('Places you can fast travel to, and the fog over the parts of the map you haven’t explored.'))}</p>
    <div class="cols">
      <div class="card">
        <h3>${esc(T('Fast travel'))}</h3>
        <p class="label">${esc(T('{0} of {1} places discovered.', c.fastTravel ? m.places : m.discovered, m.places))}</p>
        <p class="label">${esc(T('Marks every place on the map as discovered, so you can travel to all of them. Only a fixed list is rewritten, so the save doesn’t grow.'))}</p>
        <button class="btn${c.fastTravel ? ' primary' : ''}" data-act="fast-travel" aria-pressed="${c.fastTravel}" ${m.discovered < m.places || c.fastTravel ? '' : 'disabled'}>${esc(c.fastTravel ? T('Will be discovered') : T('Discover all'))}</button>
      </div>
      <div class="card">
        <h3>${esc(T('Fog'))}</h3>
        <div class="list">${regions}</div>
        <p class="label">${esc(T('Explored, by region. The grid also covers land outside the playable area, so a well explored map can show a low figure.'))}</p>
        <button class="btn${c.revealMap ? ' primary' : ''}" data-act="reveal-map" aria-pressed="${c.revealMap}">${esc(c.revealMap ? T('Will be cleared') : T('Clear the fog'))}</button>
      </div>
    </div>`;
}

const ITEM_CAT_LABEL = {
  weapons: 'Weapons', ammo: 'Ammunition', shields: 'Shields', armour: 'Armour', clothing: 'Clothing',
  jewellery: 'Jewellery', horse: 'Horse gear', food: 'Food and drink', herbs: 'Herbs', alchemy: 'Potions and alchemy',
  documents: 'Documents', keys: 'Keys', materials: 'Crafting materials', tools: 'Tools and kits', misc: 'Miscellaneous',
};
const ITEM_DB = 'https://www.gamerguides.com/kingdom-come-deliverance-ii/database';
const catLabel = k => T(ITEM_CAT_LABEL[k] || ITEM_CAT_LABEL.misc);
const IN = name => I18N.item(name);            // an item's name in the chosen language
const enIfOther = name => (IN(name) !== name ? name + ' · ' : '');

async function runCatalog() {
  const q = state.catalog.q.trim(), cat = state.catalog.cat;
  if (q.length < 2 && !cat) { state.catalog.items = []; state.catalog.total = 0; return draw(); }
  const r = await api('/api/catalog?q=' + encodeURIComponent(q.length < 2 ? '' : q) + '&cat=' + encodeURIComponent(cat) + '&lang=' + encodeURIComponent(I18N.lang))
    .catch(() => ({ items: [], total: 0, available: true }));
  state.catalog.items = r.items; state.catalog.total = r.total || r.items.length; state.catalog.available = r.available; draw();
}

const KCD2_CHEAT = 'https://github.com/pryans/kcd2-cheat';
function tablesCard() {
  if (state.model.tables) return '';
  return `
    <div class="card" style="margin-bottom:24px">
      <h3>${esc(T('Item and perk tables'))}</h3>
      <p class="label">${T('Item names, categories, the best gear, the keys and the combos need two tables from {0}, a community project. Savesmith can’t ship them, so it downloads them from there to this computer (about 2 MB, once).', `<a href="${KCD2_CHEAT}" target="_blank" rel="noopener noreferrer">kcd2-cheat</a>`)}</p>
      <div class="field" style="margin-top:12px"><button class="btn primary" data-act="get-tables" ${state.busy ? 'disabled' : ''}>${esc(T('Download the tables'))}</button></div>
    </div>`;
}

// An item's card: what the game says about it, price, weight and a link to its page (with its picture) on KCD2DB.
// The pictures are the studio's, so Savesmith links to them and doesn't show them.
const infoName = i => `<button class="info-name" data-info="${esc(i.cls)}" aria-expanded="${state.info === i.cls}">${esc(IN(i.name))}</button>`;
function infoCard(cls) {
  if (state.info !== cls) return '';
  const d = state.infoData[cls];
  if (!d) return `<div class="item-info"><p class="label">${esc(T('Loading…'))}</p></div>`;
  const facts = [d.price != null && T('Price: {0} groschen', fmtN(d.price)), d.weight != null && T('Weight: {0}', fmtN(d.weight, 2))].filter(Boolean);
  return `<div class="item-info">
    <p${d.description ? ' lang="en"' : ''} data-no-i18n>${esc(d.description || T('The game has no description for this item.'))}</p>
    ${facts.length ? `<p class="label">${esc(facts.join(' · '))}</p>` : ''}
    ${d.page ? `<p><a href="${esc(d.page)}" target="_blank" rel="noopener noreferrer">${esc(/\/potions\//.test(d.page) ? T('See its page on KCD2DB') : T('See its picture on KCD2DB'))}</a></p>` : ''}
  </div>`;
}
async function toggleInfo(cls) {
  state.info = state.info === cls ? null : cls;
  draw();
  if (!state.info || state.infoData[cls]) return;
  const d = await api('/api/item?cls=' + encodeURIComponent(cls)).catch(() => null);
  if (d) state.infoData[cls] = d; else if (state.info === cls) state.info = null;
  draw();
}

function panelItems() {
  const m = state.model, c = state.catalog;
  const added = state.changes.addItems.map((i, n) => `
    <div class="item added"><span data-no-i18n>${infoName(i)}<br><small>${esc(enIfOther(i.name) + i.cls)}</small></span>
      ${i.single ? '<span></span>' : `<input class="input qty" type="number" min="1" max="999999" value="${esc(i.amount || 1)}" data-qty="${n}" aria-label="${esc(T('Amount of {0}', IN(i.name)))}">`}
      <button class="btn small ghost" data-remove="${n}">${esc(T('Remove'))}</button>${infoCard(i.cls)}</div>`).join('');
  const hits = c.items.map(i => `
    <div class="item"><span data-no-i18n>${infoName(i)}<br><small>${esc(enIfOther(i.name))}${esc(catLabel(i.cat))} · ${esc(i.cls)}</small></span><span></span>
      <button class="btn small" data-add="${esc(i.cls)}" data-name="${esc(i.name)}">${esc(T('Add'))}</button>${infoCard(i.cls)}</div>`).join('');
  const cats = m.itemCategories || Object.keys(ITEM_CAT_LABEL);
  const invOf = k => m.items.filter(i => (i.cat || 'misc') === k).sort((a, b) => IN(a.name).localeCompare(IN(b.name), I18N.locale));
  const invCats = cats.filter(k => invOf(k).length), invCat = invCats.includes(state.invCat) ? state.invCat : '';
  const inv = (invCat ? [invCat] : invCats).map(k => {
    const its = invOf(k);
    return `<details class="inv-cat"${invCat ? ' open' : ''}><summary>${esc(catLabel(k))} <small>(${its.length})</small></summary>
      ${its.map(i => `<div class="item"><span data-no-i18n>${esc(IN(i.name))}</span><small>${i.amount ?? ''}</small><span></span></div>`).join('')}</details>`;
  }).join('');
  const invSel = `<div class="search" style="margin-bottom:12px"><select class="input" id="inv-c" aria-label="${esc(T('Category'))}"><option value="">${esc(T('All categories'))}</option>
      ${invCats.map(k => `<option value="${k}"${k === invCat ? ' selected' : ''}>${esc(catLabel(k))} (${invOf(k).length})</option>`).join('')}</select></div>`;
  const worn = m.items.filter(i => i.equipped).sort((a, b) => b.wear - a.wear);
  const pct = i => Math.round((1 - i.wear) * 100);
  const toFix = worn.filter(i => i.wear > 0 || i.dirt > 0).length;
  const fix = state.changes.repair;
  const wornRows = worn.map(i => `<div class="item"><span data-no-i18n>${esc(IN(i.name))}</span>
      <small>${esc(fix && i.wear > 0 ? '100 %' : pct(i) + ' %')}${i.dirt > 0 && !fix ? ' · ' + esc(T('dirty {0} %', Math.round(i.dirt * 100))) : ''}</small><span></span></div>`).join('');
  const bg = m.bestGear || { gear: [], ammo: [] }, ammoSel = state.bestAmmo || (bg.ammo[0] && bg.ammo[0].cls);
  const best = bg.gear.length ? `
    <div class="card" style="margin-bottom:24px">
      <h3>${esc(T('Best gear'))}</h3>
      <p class="label">${esc(T('The strongest armour for each slot, the Duelling longsword, Ranyek’s bow and the reinforced heavy crossbow, plus the ammunition you choose. The save holds no item stats, so the pieces are chosen by name from guides. Each comes at its own top quality (gold for the armour and the bow, silver for the sword and the crossbow): only a smith goes beyond that.'))}</p>
      <p class="label" data-no-i18n>${esc(bg.gear.map(i => IN(i.name)).join(', '))}</p>
      <div class="search">
        <select class="input" id="bg-ammo" aria-label="${esc(T('Ammunition'))}">${bg.ammo.map(a => `<option value="${esc(a.cls)}"${a.cls === ammoSel ? ' selected' : ''}>${esc(IN(a.name))}</option>`).join('')}</select>
        <input class="input qty" id="bg-qty" type="number" min="0" max="9999" value="${esc(state.bestQty ?? 100)}" aria-label="${esc(T('Amount of ammunition'))}">
      </div>
      <div class="field" style="margin-top:12px"><button class="btn primary" data-act="best-gear">${esc(T('Add the best gear'))}</button></div>
    </div>` : '';
  const kit = (id, title, text, list) => list && list.length ? `
    <div class="card" style="margin-bottom:24px">
      <h3>${esc(T(title))}</h3>
      <p class="label">${esc(T(text))}</p>
      <p class="label" data-no-i18n>${esc(list.map(i => IN(i.name)).join(', '))}</p>
      <div class="search">
        <input class="input qty" id="kit-qty-${id}" type="number" min="1" max="999" value="${esc((state.kitQty || {})[id] ?? 20)}" aria-label="${esc(T('Amount of each'))}">
        <button class="btn" data-act="kit" data-kit="${id}">${esc(T('Add {0} of each', (state.kitQty || {})[id] ?? 20))}</button>
      </div>
    </div>` : '';
  const kits = kit('alchemyKit', 'Alchemist’s kit', 'What each recipe asks for is in the game’s tables, not in the save, so crafting can’t be made free. This is the closest thing: a stock of the usual ingredients (fresh herbs, which the game dries itself, wine, schnapps, lard, and the charcoal, sulphur and saltpetre of the shot recipes).', bg.alchemyKit)
    + kit('smithKit', 'Blacksmith’s kit', 'A stock of the smith’s usual materials: iron, the steels, copper, silver, horn, antlers, exotic wood and charcoal.', bg.smithKit);
  const craft = craftCards();
  const keys = m.keys || [];
  const keyCard = `
    <div class="card" style="margin-bottom:24px">
      <h3>${esc(T('Every key'))}</h3>
      <p class="label">${esc(T('The {0} keys of the game you don’t have yet, so no door or chest stays shut. Some belong to quests: having one early may skip a step of its quest.', keys.length))}</p>
      <div class="field" style="margin-top:12px"><button class="btn" data-act="all-keys" ${keys.length ? '' : 'disabled'}>${esc(T('Add every key ({0})', keys.length))}</button></div>
    </div>`;
  const more = c.total > c.items.length ? `<p class="label">${esc(T('Showing {0} of {1}. Type part of the name to narrow it down.', c.items.length, c.total))}</p>` : '';
  return `
    <div class="panel-head"><h2>${esc(T('Items'))}</h2>${tested()}</div>
    <p class="panel-intro">${esc(T('Search an item by its name (in English, or in Spanish when Savesmith is in Spanish) or by its ID, or browse a category, and add it to the inventory. If you already have one of that item, Savesmith copies it, which is what was tested on a PS5.'))}</p>
    <div class="card" style="margin-bottom:24px">
      <h3>${esc(T('What you wear ({0})', worn.length))}</h3>
      <p class="label">${esc(T('Condition of each piece: 100 % is as new. Repairing puts the worn pieces back to 100 % and washes off dirt and blood, as a smith and a bath would. Only values the save already holds are rewritten, so it doesn’t grow.'))} ${esc(T('Untested on PS5'))}.</p>
      <div class="list">${wornRows || `<p class="label">${esc(T('You aren’t wearing anything.'))}</p>`}</div>
      <div class="field" style="margin-top:12px"><button class="btn${fix ? ' primary' : ''}" data-act="repair" aria-pressed="${fix}" ${toFix || fix ? '' : 'disabled'}>${esc(fix ? T('Will be repaired and cleaned') : T('Repair and clean ({0})', toFix))}</button></div>
    </div>
    ${tablesCard()}
    ${best}
    ${craft}
    ${kits}
    ${keyCard}
    <div class="cols">
      <div>
        <h3>${esc(T('Search'))}</h3>
        <div class="search"><input class="input" id="cat-q" placeholder="${esc(T('E.g. longsword, bandage, saviour'))}" value="${esc(c.q)}" autocomplete="off" aria-label="${esc(T('Search items'))}">
          <select class="input" id="cat-c" aria-label="${esc(T('Category'))}"><option value="">${esc(T('All categories'))}</option>
            ${cats.map(k => `<option value="${k}"${k === c.cat ? ' selected' : ''}>${esc(catLabel(k))}</option>`).join('')}</select></div>
        <p class="label">${T('Categories are worked out from each item’s name, so a few may be in the wrong group. To find an item’s ID, look it up in the {0} and paste the ID here.', `<a href="${ITEM_DB}" target="_blank" rel="noopener noreferrer">${esc(T('Gamer Guides item database'))}</a>`)}</p>

        <p class="label">${esc(T('Select an item’s name to see what it is.'))}</p>
        <div class="list" id="cat-list">${hits || `<p class="label">${esc(c.q || c.cat ? T('No results.') : T('Type at least two letters or choose a category.'))}</p>`}${more}</div>
      </div>
      <div>
        <h3>${esc(T('To add'))}${state.changes.addItems.length ? ` (${state.changes.addItems.length})` : ''}</h3>
        <div class="list">${added || `<p class="label">${esc(T('Nothing yet.'))}</p>`}</div>
        <h3 style="margin-top:24px">${esc(T('In the inventory ({0})', m.items.length))}</h3>
        ${invSel}
        <div class="list">${inv}</div>
      </div>
    </div>`;
}

const QUALITIES = [['weak', 'Weak'], ['normal', 'Normal'], ['strong', 'Strong'], ['henry', 'Henry’s']];
const BASES = { Water: 'water', Wine: 'wine', Oil: 'oil', Schnapps: 'spirits' };
const clampQty = v => Math.max(1, Math.min(999, parseInt(v, 10) || 1));
const byName = (a, b) => IN(a.name).localeCompare(IN(b.name), I18N.locale);

function craftState() {
  const cr = state.model.crafting || { recipes: [], potions: [] }, s = state.craft || (state.craft = { q: 10, n: 1, quality: 'henry' });
  const potion = cr.potions.find(p => p.name === s.potion) || [...cr.potions].sort(byName)[0];
  const quality = potion && (potion.variants[s.quality] ? s.quality : 'normal');
  const recipe = cr.recipes.find(r => r.id === s.recipe) || [...cr.recipes].sort(byName)[0];
  return { cr, s, potion, quality, recipe };
}

// Any potion in any amount, and exactly the materials one recipe takes.
function craftCards() {
  const { cr, s, potion, quality, recipe } = craftState();
  let out = '';
  if (potion) out += `
    <div class="card" style="margin-bottom:24px">
      <h3>${esc(T('Potions'))}</h3>
      <p class="label">${esc(T('Any potion, already brewed, in the quality and amount you want.'))}</p>
      <div class="search">
        <select class="input" id="po-name" aria-label="${esc(T('Potion'))}">${[...cr.potions].sort(byName).map(p => `<option value="${esc(p.name)}"${p === potion ? ' selected' : ''}>${esc(IN(p.name))}</option>`).join('')}</select>
        <select class="input" id="po-quality" aria-label="${esc(T('Quality'))}">${QUALITIES.filter(([k]) => potion.variants[k]).map(([k, l]) => `<option value="${k}"${k === quality ? ' selected' : ''}>${esc(T(l))}</option>`).join('')}</select>
        <input class="input qty" id="po-qty" type="number" min="1" max="999" value="${esc(s.q)}" aria-label="${esc(T('Amount'))}">
        <button class="btn" data-act="add-potion">${esc(T('Add potions'))}</button>
      </div>
      <p style="margin-top:12px">${infoName(potion.variants[quality])}</p>${infoCard(potion.variants[quality].cls)}
    </div>`;
  if (recipe) {
    const group = (k, l) => `<optgroup label="${esc(T(l))}">${cr.recipes.filter(r => r.kind === k).sort(byName).map(r => `<option value="${esc(r.id)}"${r === recipe ? ' selected' : ''}>${esc(IN(r.name))}</option>`).join('')}</optgroup>`;
    out += `
    <div class="card" style="margin-bottom:24px">
      <h3>${esc(T('Materials for a recipe'))}</h3>
      <p class="label">${esc(T('Exactly what one recipe takes, times the number you want to make. The amounts come from public guides, not from the game.'))}</p>
      <div class="search">
        <select class="input" id="re-name" aria-label="${esc(T('Recipe'))}">${group('smithing', 'Blacksmithing')}${group('alchemy', 'Alchemy')}</select>
        <input class="input qty" id="re-qty" type="number" min="1" max="999" value="${esc(s.n)}" aria-label="${esc(T('How many to make'))}">
        <button class="btn" data-act="add-materials">${esc(T('Add the materials'))}</button>
      </div>
      <p data-no-i18n>${esc(recipe.items.map(i => `${i.single ? 1 : i.q * s.n} × ${IN(i.name)}`).join(', '))}</p>
      ${recipe.base ? `<p class="label">${esc(T('Base: {0}. The alchemy bench has it.', T(BASES[recipe.base])))}</p>` : ''}
      ${recipe.unsure ? `<p><span class="sign warn">${esc(T('Check it in the game:'))} ${esc(T(recipe.unsure))}</span></p>` : ''}
    </div>`;
  }
  return out;
}

function addAmount(it, q, single) {
  const add = state.changes.addItems, e = add.find(x => x.cls === it.cls);
  if (e) { if (!single) { e.amount = (e.amount || 0) + q; e.single = false; } } else add.push({ cls: it.cls, name: it.name, amount: single ? 1 : q, single });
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
      <ol><li>${esc(T('Encrypt the new zip.'))}</li><li>${esc(T('On the PS5, delete the KCD2 save you are replacing and close the game.'))}</li><li>${T('Send the encrypted save to the PS5 and load {0}.', `<strong>${esc(state.save)}</strong>`)}</li></ol>
      <h3 style="margin-top:18px">${esc(T('Changes made'))}</h3>
      <ul>${r.log.map(l => `<li>${esc(T(l))}</li>`).join('')}</ul>
      <div class="field" style="margin-top:18px"><button class="btn primary" data-act="again">${esc(T('Keep editing'))}</button><button class="btn" data-act="zips">${esc(T('Choose another zip'))}</button></div>
    </div>`;
}

/* ---------- draw */
function draw() {
  const views = { connect: viewConnect, zips: viewZips, saves: viewSaves, editor: viewEditor, done: viewDone };
  const focusId = document.activeElement?.id;
  const caret = document.activeElement?.selectionStart;
  render(views[state.view]());
  if (focusId && $('#' + focusId)) { const el = $('#' + focusId); el.focus(); try { el.setSelectionRange(caret, caret); } catch { /* not a text input */ } }
  const n = changeList().length, bar = $('#bar');
  bar.hidden = !n || ['done', 'zips', 'connect'].includes(state.view);
  $('#bar-count').textContent = n === 1 ? T('1 change not saved') : T('{0} changes not saved', n);
  const cur = state.saves.find(s => s.save === state.save);
  $('#bar-target').textContent = cur ? T('Save: {0}', `${T(cur.type)} ${cur.id ?? ''} · ${cur.region} · ${cur.when}`) : '';
  $('#bar-export').disabled = state.busy;
  $('#bar-export').textContent = state.busy ? T('Saving…') : T('Save changes');
}

/* ---------- events */
function setLevel(kind, name, value) {
  const m = state.model, list = kind === 'skill' ? m.skills : m.attributes, base = list.find(s => s.name === name);
  const min = kind === 'skill' ? 5 : 1;
  const v = Math.max(min, Math.min(MAX, value));
  const ch = kind === 'skill' ? state.changes.skills : state.changes.attributes;
  if (v === base.level) delete ch[name]; else ch[name] = v;
}

let searchTimer;
document.addEventListener('input', e => {
  if (e.target.id === 'g-in') {
    const v = parseNumber(e.target.value);
    state.changes.groschen = Number.isFinite(v) && v >= 0 && v <= 400000000 ? Math.round(v * 10) / 10 : null;
    draw();
  } else if (e.target.id === 'cat-q') {
    state.catalog.q = e.target.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(runCatalog, 200);
  } else if (e.target.dataset.vital !== undefined) {
    const v = parseNumber(e.target.value);
    if (Number.isFinite(v)) { setVital(e.target.dataset.vital, v); draw(); }
  } else if (e.target.dataset.ppin !== undefined) {
    const v = parseInt(e.target.value, 10), [kind, name] = e.target.dataset.ppin.split(':');
    if (Number.isFinite(v)) { setPP(name, v, kind); draw(); }
  } else if (e.target.dataset.qty !== undefined) {
    const n = +e.target.dataset.qty, v = parseInt(e.target.value, 10);
    state.changes.addItems[n].amount = Number.isFinite(v) && v > 0 ? Math.min(v, 999999) : 1;
  }
});

document.addEventListener('change', async e => {
  if (e.target.id === 'lang') { await I18N.set(e.target.value); draw(); if (state.catalog && (state.catalog.q.trim().length > 1 || state.catalog.cat)) runCatalog(); }
  else if (e.target.id === 'cat-c') { state.catalog.cat = e.target.value; runCatalog(); }
  else if (e.target.id === 'inv-c') { state.invCat = e.target.value; draw(); }
  else if (['po-name', 'po-quality', 'po-qty', 're-name', 're-qty'].includes(e.target.id)) {
    const c = craftState().s, v = e.target.value;
    ({ 'po-name': () => { c.potion = v; }, 'po-quality': () => { c.quality = v; }, 'po-qty': () => { c.q = clampQty(v); },
      're-name': () => { c.recipe = v; }, 're-qty': () => { c.n = clampQty(v); } })[e.target.id]();
    draw();
  }
});

document.addEventListener('click', async e => {
  const t = e.target.closest('button');
  if (!t || t.closest('dialog')) return;
  const d = t.dataset;
  if (d.zip) return openZip(d.zip);
  if (d.save) return openSave(d.save);
  if (d.task) { state.tab = d.task; state.view = 'editor'; draw(); window.scrollTo(0, 0); return $('#app').focus({ preventScroll: true }); }
  if (d.tab) { state.tab = d.tab; return draw(); }
  if (d.g) { state.changes.groschen = Math.round(((state.changes.groschen ?? state.model.groschen) + +d.g) * 10) / 10; return draw(); }
  if (d.gset) { state.changes.groschen = +d.gset; return draw(); }
  if (d.lvl) { const [k, n, step] = d.lvl.split(':'); const ch = k === 'skill' ? state.changes.skills : state.changes.attributes; const base = (k === 'skill' ? state.model.skills : state.model.attributes).find(s => s.name === n); setLevel(k, n, (ch[n] ?? base.level) + +step); return draw(); }
  if (d.trophy) { toggleTrophy(d.trophy); return draw(); }
  if (d.recipes) { const l = state.changes.recipes, i = l.indexOf(d.recipes); if (i < 0) l.push(d.recipes); else l.splice(i, 1); return draw(); }
  if (d.pp) { const [kind, n, step] = d.pp.split(':'); setPP(n, pp(n, false, kind) + +step, kind); return draw(); }
  if (d.lvlset) { const [k, n, v] = d.lvlset.split(':'); setLevel(k, n, +v); return draw(); }
  if (d.console) return flowAction('/api/ps5/select', { hostId: d.console });
  if (d.choose) return flowAction('/api/ps5/choose', { entryId: +d.choose });
  if (d.lib) return flowAction('/api/ps5/decrypt', { library: d.lib });
  if (d.info) return toggleInfo(d.info);
  if (d.add) { state.changes.addItems.push({ cls: d.add, name: d.name, amount: 1 }); return draw(); }
  if (d.remove !== undefined) { state.changes.addItems.splice(+d.remove, 1); return draw(); }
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
    case 'powerful':
      state.model.skills.forEach(s => setLevel('skill', s.name, MAX));
      if ((state.changes.groschen ?? state.model.groschen) < 100000) state.changes.groschen = 100000;
      toast(T('Skills to 30 and {0} groschen. Review and save.', fmtN(100000))); return draw();
    case 'max-skills': state.model.skills.forEach(s => setLevel('skill', s.name, MAX)); return draw();
    case 'reset-skills': state.changes.skills = {}; return draw();
    case 'max-attrs': state.model.attributes.forEach(a => setLevel('attr', a.name, MAX)); return draw();
    case 'reset-attrs': state.changes.attributes = {}; return draw();
    case 'pp-10': state.model.skills.forEach(s => setPP(s.name, Math.max(pp(s.name), 10))); return draw();
    case 'reset-pp': state.changes.perkPoints = {}; state.changes.attrPerkPoints = {}; return draw();
    case 'fast-travel': state.changes.fastTravel = !state.changes.fastTravel; return draw();
    case 'reveal-map': state.changes.revealMap = !state.changes.revealMap; return draw();
    case 'get-tables': {
      state.busy = true; draw();
      try {
        await api('/api/tables/download', {});
        state.model = null; await openSave(state.save);
        toast(T('Tables downloaded.'));
      } catch (e) { toast(T('Could not download the tables: {0}', e.message)); }
      state.busy = false; return draw();
    }
    case 'combos': state.changes.combos = !state.changes.combos; return draw();
    case 'all-keys': {
      const add = state.changes.addItems;
      for (const k of state.model.keys) if (!add.some(i => i.cls === k.cls)) add.push({ cls: k.cls, name: k.name, amount: 1, single: true });
      return draw();
    }
    case 'add-potion': {
      const { s, potion, quality } = craftState();
      s.q = clampQty(document.getElementById('po-qty').value);
      addAmount(potion.variants[quality], s.q, false);
      return draw();
    }
    case 'add-materials': {
      const { s, recipe } = craftState();
      s.n = clampQty(document.getElementById('re-qty').value);
      for (const i of recipe.items) addAmount(i, i.q * s.n, i.single);
      return draw();
    }
    case 'kit': {
      const id = d.kit, list = state.model.bestGear[id] || [], add = state.changes.addItems;
      const q = Math.max(1, Math.min(999, parseInt(document.getElementById('kit-qty-' + id).value, 10) || 20));
      state.kitQty = { ...(state.kitQty || {}), [id]: q };
      for (const i of list) { const e = add.find(x => x.cls === i.cls); if (e) e.amount = q; else add.push({ cls: i.cls, name: i.name, amount: q }); }
      return draw();
    }
    case 'all-trophies': (state.model.trophies || []).forEach(t => toggleTrophy(t.id, true)); return draw();
    case 'recipe-papers': {
      const add = state.changes.addItems;
      for (const p of state.model.recipePapers) if (!add.some(i => i.cls === p.cls)) add.push({ cls: p.cls, name: p.name, amount: 1, single: true });
      return draw();
    }
    case 'best-gear': {
      const bg = state.model.bestGear, add = state.changes.addItems, has = cls => add.some(i => i.cls === cls);
      for (const i of bg.gear) if (!has(i.cls)) add.push({ cls: i.cls, name: i.name, amount: 1, single: true });
      const a = document.getElementById('bg-ammo').value, q = parseInt(document.getElementById('bg-qty').value, 10);
      state.bestAmmo = a; state.bestQty = Number.isFinite(q) ? q : 100;
      const ammo = bg.ammo.find(x => x.cls === a);
      if (ammo && q > 0) { const e = add.find(i => i.cls === a); if (e) e.amount = q; else add.push({ cls: a, name: ammo.name, amount: Math.min(q, 9999) }); }
      return draw();
    }
    case 'repair': state.changes.repair = !state.changes.repair; return draw();
    case 'vitals-full': Object.entries(VITALS_FULL).forEach(([k, v]) => setVital(k, Math.max(v, state.model.vitals[k]))); return draw();
    case 'carry': {
      const c = state.changes, was = state.model.carryBonus > 0, on = !(c.carryBonus === null ? was : c.carryBonus > 0);
      c.carryBonus = on === was ? null : +on;
      return draw();
    }
    case 'reset-vitals': state.changes.vitals = {}; state.changes.carryBonus = null; return draw();
    case 'again': state.view = 'saves'; state.result = null; return draw();
  }
});

$('#bar-discard').addEventListener('click', async () => { if (await ask(T('Discard all the changes?'), T('Discard'))) { resetChanges(); draw(); } });
$('#bar-review').addEventListener('click', () => { $('#review-list').innerHTML = changeList().map(l => `<li>${esc(l)}</li>`).join(''); $('#review').showModal(); });
$('#bar-export').addEventListener('click', async () => {
  if (state.busy) return;
  state.busy = true; draw();
  try {
    state.result = await api('/api/export', { zip: state.zip, save: state.save, changes: payload() });
    resetChanges(); state.view = 'done';
    state.zips = await api('/api/zips'); state.flow = await api('/api/state');
  } catch (e) { toast(T('Could not save: {0}', e.message)); }
  state.busy = false; draw(); window.scrollTo(0, 0);
});

async function init() {
  try { state.zips = await api('/api/zips'); state.flow = await api('/api/state'); }
  catch (e) { return render(`<p class="error">${T('The server doesn’t answer: {0}. Start {1}.', esc(e.message), '<code>python games/kcd2/tools/webui.py</code>')}</p>`); }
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
  if (t && !t.running && t.stage === 'done' && t.result?.zip && state.openedTask !== t.id && ['download', 'decrypt'].includes(t.kind)) {
    state.openedTask = t.id;
    state.zips = await api('/api/zips');
    const z = state.zips.find(x => x.kind === 'ps5' && t.result.library.replace(/\\/g, '/').endsWith(x.zip.split('/')[0].slice(4)));
    if (z) { toast(T('Saves downloaded and decrypted.')); return openZip(z.zip); }
  }
  if (['connect', 'done'].includes(state.view)) draw();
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
const HOME_READY = 'Wait for the home screen, with Kingdom Come: Deliverance II closed.';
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
  key_rate_limited: { title: 'GarlicSaves asks to slow down',
    why: 'GarlicSaves takes only so many requests a minute from each sign-in.',
    steps: ['Wait a minute.', AGAIN] },
  key_refused: { title: 'GarlicSaves turned your sign-in down',
    why: 'Savesmith’s sign-in at GarlicSaves expired or was closed (for example by signing in on a fourth installation).',
    steps: ['Sign out and sign in to GarlicSaves again.', AGAIN] },
  not_signed_in: { title: 'Sign in to GarlicSaves first', why: 'The transfer keys come from GarlicSaves.', steps: ['Sign in to GarlicSaves.'] },
  no_save: { title: 'There are no Kingdom Come: Deliverance II saves on this PS5', why: 'The PS5 lists no save of the game.',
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
  return `<p><strong>${esc(T(e.title))}</strong></p><p>${esc(T(e.why))}</p>
    ${e.steps.length ? `<ol class="fix">${e.steps.map(s => `<li>${esc(stepText(s))}</li>`).join('')}</ol>` : ''}`;
}

function taskCard() {
  const t = state.flow?.task;
  if (!t) return '';
  const pct = t.progress && t.progress.total ? Math.round(100 * t.progress.done / t.progress.total) : null;
  const sign = t.error ? 'bad' : t.running ? 'warn' : 'ok';
  const saves = t.kind === 'download' && t.stage === 'choose' && t.running ? (state.flow.saves || []) : [];
  const canCancel = ['download', 'send'].includes(t.kind) && t.running && CANCELLABLE.includes(t.stage);
  return `<div class="card task-card${t.error ? ' failed' : ''}${t.stage === 'power' ? ' attention' : ''}" aria-live="polite">
    <div class="task-head"><h3>${esc(T(TASK_LABEL[t.kind] || t.kind))}</h3><span class="sign ${sign}">${esc(T(STAGE_LABEL[t.stage] || t.stage))}</span></div>
    ${stepStrip(t)}
    ${t.error ? errorCard(t) : `<p>${esc(T(t.message))}${t.wait ? ` (${t.wait} s)` : ''}</p>`}
    ${powerStuck(t)}
    ${pct !== null && t.running ? `<div class="track big" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><i style="width:${pct}%"></i></div>
      <small class="label">${esc(T('{0} % · {1} of {2} MB', pct, fmtN(t.progress.done / 1048576), fmtN(t.progress.total / 1048576)))}</small>` : ''}
    ${saves.length ? `<p class="label">${esc(T('Choose now: the PS5 is waiting in Data Transfer.'))}</p><div class="profiles">${saves.map(s => `
      <button class="profile" data-choose="${s.id}"><span class="avatar">${esc((s.userName || '?').slice(0, 1).toUpperCase())}</span>
        <span><strong data-no-i18n>${esc(s.userName)}</strong><small>${esc(s.title)} · ${fmtN(s.size / 1048576)} MB</small></span></button>`).join('')}</div>` : ''}
    ${t.kind === 'send' && t.running && t.stage === 'delete_save' ? `<ol class="fix">
      <li>${esc(T('Close Kingdom Come: Deliverance II on the PS5.'))}</li>
      <li>${esc(T('Delete its save: Settings › Saved Data and Game/App Settings › Saved Data (PS5) › Console Storage › Delete, then choose Kingdom Come: Deliverance II. The PS5 won’t take the new save while the old one is there.'))}</li>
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
      <p>${T('Open {0} and enter this code:', `<a href="${esc(g.signin.verification_uri)}" target="_blank" rel="noopener noreferrer">${esc(g.signin.verification_uri)}</a>`)}</p>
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
      <div><h3>${esc(T('3. Download saves'))}</h3><p>${esc(T('First: save in the game, close it and leave the PS5 on its home screen. Savesmith downloads the KCD2 saves (about 530 MB) and decrypts them; it takes a few minutes. During the download it asks you to press the console’s power button for one second.'))}</p></div>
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
    ${t && t.kind === 'send' ? taskCard() : ''}
    <div class="card done-card" style="margin-top:20px">
      <h3>${esc(T('How the send-back goes'))}</h3>
      <ol><li>${esc(T('Savesmith encrypts the save with GarlicSaves. Don’t delete anything on the PS5 yet.'))}</li>
        <li>${esc(T('Once it is encrypted, Savesmith asks you to delete the KCD2 save on the PS5 (the console only takes the new one when the old one is gone). Your original copy stays on this PC.'))}</li>
        <li>${esc(T('Then, on the PS5, open Settings › System › System Software › Data Transfer and choose “Savesmith”. Don’t press the power button: Savesmith does it by itself.'))}</li></ol>
      <h3 style="margin-top:18px">${esc(T('Changes'))}</h3><ul>${r.log.map(l => `<li>${esc(T(l))}</li>`).join('')}</ul>
      <div class="field" style="margin-top:18px">
        <button class="btn primary" data-act="send" ${t && t.running ? 'disabled' : ''}>${esc(T('Encrypt and send to the PS5'))}</button>
        <button class="btn" data-act="again">${esc(T('Keep editing'))}</button></div>
    </div>`;
}

/* ---------- start: the language first, then the page */
(async () => {
  const sel = $('#lang');
  const code = I18N.chosen();
  sel.innerHTML = I18N.LANGS.map(([c, name]) => `<option value="${c}" lang="${c}"${c === code ? ' selected' : ''}>${name}</option>`).join('');
  await I18N.use(code);
  init();
})();
