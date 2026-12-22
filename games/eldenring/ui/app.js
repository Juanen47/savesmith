'use strict';
/* The Elden Ring editor. core/ui/shared.js, loaded before it, has the connection to the PS5, the downloads and the frame
   of the page. A "save" here is a character: the PS5 keeps them all in one file. */

const MAX_ATTR = 99;
const ICONS = {
  runes: '<circle cx="12" cy="9" r="5.5"/><path d="M12 14.5V21M8.5 18h7M12 6.5v5M9.8 9h4.4"/>',
  attrs: '<path d="M4 20 20 4M14 4h6v6M7 13l4 4M5 15l4 4"/>',
  items: '<path d="M12 3 5 9l3 11h8l3-11zM5 9h14M12 3l-2.5 6L12 20l2.5-11z"/>',
};
const icon = k => `<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[k]}</svg>`;

const state = {
  zips: [], zip: null, saves: [], save: null, model: null,
  view: 'connect', tab: 'runes', result: null, busy: false, flow: null, showLog: false, openedTask: null,
  changes: null, find: { q: '', cat: '' },
};
resetChanges();

/* ---------- changes: goods is {ID: how many to add} */
function resetChanges() { state.changes = { runes: null, attributes: {}, goods: {} }; }
const good = id => state.model.goods.find(g => g.id === +id);
const newLevel = m => m.level + m.attributes.reduce((n, a) => n + (state.changes.attributes[a.name] ?? a.level) - a.level, 0);

function changeList() {
  const c = state.changes, m = state.model, out = [];
  if (!m) return out;
  if (c.runes !== null) out.push(T('Runes: {0} → {1}', fmtN(m.runes), fmtN(c.runes)));
  for (const a of m.attributes) if (c.attributes[a.name] !== undefined) out.push(T('{0}: level {1} → {2}', T(a.label), a.level, c.attributes[a.name]));
  for (const [id, n] of Object.entries(c.goods)) out.push(T('Add {0}', `${I18N.item(good(id).name)} ×${n}`));
  return out;
}
function tabCount(tab) {
  const c = state.changes;
  return { runes: c.runes !== null ? 1 : 0, attrs: Object.keys(c.attributes).length, items: Object.keys(c.goods).length }[tab];
}
function payload() {
  const c = state.changes;
  return { runes: c.runes, attributes: { ...c.attributes }, goods: Object.entries(c.goods).map(([id, amount]) => ({ id: +id, amount })) };
}
function setRunes(v) {
  const m = state.model, n = Math.max(0, Math.min(m.runesMax, Math.round(v)));
  state.changes.runes = n === m.runes ? null : n;
}
function setAttr(name, v) {
  const a = state.model.attributes.find(x => x.name === name), n = Math.max(a.level, Math.min(MAX_ATTR, v));
  if (n === a.level) delete state.changes.attributes[name]; else state.changes.attributes[name] = n;
}
function setGood(id, n) {
  const g = good(id), v = Math.max(0, Math.min(g.max - g.held, Math.round(n) || 0));
  if (v) state.changes.goods[id] = v; else delete state.changes.goods[id];
}

/* ---------- views */
const played = h => (h < 1 ? T('{0} min', Math.round(h * 60)) : T('{0} h', fmtN(h, 1)));

function characterCard(s) {
  return `<button class="save-card" data-save="${esc(s.save)}" aria-pressed="${s.save === state.save}">
    <span class="pill">${esc(T('Level {0}', s.level))}</span>
    <span class="place" data-no-i18n>${esc(s.name)}</span>
    <small>${esc(T(s.class))} · ${esc(played(s.hours))}</small>
  </button>`;
}

function viewSaves() {
  setStep(state.model ? 3 : 2);
  const cur = state.saves.find(s => s.save === state.save), m = state.model;
  if (!cur) return `<h1 class="hero-title">${esc(T('No characters'))}</h1><p class="lead">${esc(T('This save has no character yet. Create one in the game, save and download it again.'))}</p>`;
  const blocked = m && m.problems.length;
  const tasks = !m ? `<p class="loading">${esc(T('Reading the character…'))}</p>`
    : blocked ? `<div class="note"><strong>${esc(T('Savesmith can’t edit this character'))}</strong><p>${esc(T('Its data doesn’t match what Savesmith expects, so it leaves the character alone rather than risk damaging it.'))}</p></div>`
    : `<h2 class="section-title">${esc(T('What do you want to change?'))}</h2><div class="tasks">
      ${task('runes', T('Runes'), T('The runes you carry.'), T('Now {0}', `<span class="money">${fmtN(m.runes)}</span>`))}
      ${task('attrs', T('Attributes'), T('Strength, dexterity, intelligence, faith and arcane. The level goes up with them.'), T('Level {0}', m.level))}
      ${task('items', T('Items'), T('Smithing stones, gloveworts, crafting materials and consumables.'), T('{0} to choose from', m.goods.length))}
    </div>
    <div class="note"><strong>${esc(T('Play offline'))}</strong><p>${esc(T('Going online with an edited save can get your account banned. In the game: System › Network › Launch Setting › Play Offline.'))}</p></div>`;
  return `
    <div class="eyebrow"><span class="pill">${esc(T('Level {0}', cur.level))}</span><span>${esc(T(cur.class))}</span>
      <button class="btn small ghost" data-act="zips">${esc(T('Change save'))}</button></div>
    <h1 class="hero-title" data-no-i18n>${esc(cur.name)}</h1>
    <p class="lead">${m ? T('{0} and {1} played.', `<span class="money">${esc(T('{0} runes', fmtN(m.runes)))}</span>`, esc(played(cur.hours))) : ''}</p>
    <div class="strip" role="group" aria-label="${esc(T('Characters'))}">${state.saves.map(characterCard).join('')}</div>${tasks}`;
}

const TABS = [['runes', 'Runes'], ['attrs', 'Attributes'], ['items', 'Items']];
const tested = () => `<span class="sign ok">${esc(T('Tested on PS5'))}</span>`;

function viewEditor() {
  setStep(3);
  const cur = state.saves.find(s => s.save === state.save);
  const tabs = TABS.map(([k, l]) => {
    const n = tabCount(k);
    return `<button class="tab" role="tab" data-tab="${k}" aria-selected="${state.tab === k}">${icon(k).replace('<svg', '<svg width="18" height="18" stroke="currentColor"')}${esc(T(l))}${n ? `<span class="count">${n}</span>` : ''}</button>`;
  }).join('');
  return `
    <div class="crumbs"><button class="btn small ghost back" data-act="tasks">‹ ${esc(T('All tasks'))}</button>
      <strong data-no-i18n>${esc(cur.name)}</strong><span>${esc(T('Level {0}', newLevel(state.model)))}</span></div>
    <div class="tabs" role="tablist">${tabs}</div>
    ${{ runes: panelRunes, attrs: panelAttrs, items: panelItems }[state.tab]()}`;
}

function panelRunes() {
  const m = state.model, v = state.changes.runes ?? m.runes, changed = state.changes.runes !== null;
  return `
    <div class="panel-head"><h2>${esc(T('Runes'))}</h2>${tested()}</div>
    <p class="panel-intro">${esc(T('Change the runes you carry. If you die, you drop them as usual.'))}</p>
    <div class="purse">
      <div class="coin"><small>${esc(T('You carry'))}</small><span class="big">${fmtN(v)}</span><small>${esc(T('runes'))}</small></div>
      <div class="card${changed ? ' changed' : ''}">
        <div class="label">${T('In the save now: {0}', `<span class="money">${fmtN(m.runes)}</span>`)}</div>
        <div class="field">
          <label class="label" for="r-in" style="width:100%">${esc(T('Runes'))}</label>
          <input class="input" id="r-in" inputmode="numeric" value="${esc(fmtN(v))}" autocomplete="off">
          ${[10000, 100000, 1000000].map(n => `<button class="btn small" data-runes="${n}">+${fmtN(n)}</button>`).join('')}
        </div>
        ${changed ? `<p class="was">${esc(T('Changed. Save your changes to keep it.'))}</p>` : ''}
      </div>
    </div>`;
}

function panelAttrs() {
  const m = state.model, row = a => {
    const v = state.changes.attributes[a.name] ?? a.level, changed = v !== a.level, label = T(a.label);
    return `<div class="row${changed ? ' changed' : ''}">
      <span class="name">${esc(label)}${changed ? `<small>${esc(T('level {0} now', a.level))}</small>` : ''}</span>
      <span class="track" aria-hidden="true"><i style="width:${v / MAX_ATTR * 100}%"></i><b style="width:${a.level / MAX_ATTR * 100}%"></b></span>
      ${a.safe ? `<span class="stepper" role="group" aria-label="${esc(T('{0} level', label))}">
        <button data-attr="${a.name}:-1" aria-label="${esc(T('Lower'))}"${v <= a.level ? ' disabled' : ''}>−</button>
        <input class="input qty" id="attr-${a.name}" data-attrin="${a.name}" inputmode="numeric" value="${v}" aria-label="${esc(T('{0} level', label))}" autocomplete="off">
        <button data-attr="${a.name}:1" aria-label="${esc(T('Raise'))}"${v >= MAX_ATTR ? ' disabled' : ''}>+</button>
        <button data-attr="${a.name}:99" class="btn small max" aria-label="${esc(T('Highest level'))}">${esc(T('Max'))}</button></span>`
        : `<span class="label">${v}</span>`}</div>`;
  };
  return `
    <div class="panel-head"><h2>${esc(T('Attributes'))}</h2><span class="sign warn">${esc(T('Tested on PS5 with strength; not yet with the others'))}</span></div>
    <p class="panel-intro">${esc(T('Raising an attribute raises your level with it, as in the game, and costs no runes. They can’t go below what the character has now.'))}</p>
    <p class="lead">${newLevel(m) !== m.level ? T('Level {0} → {1}', m.level, `<strong>${newLevel(m)}</strong>`) : esc(T('Level {0}', m.level))}</p>
    <div class="levels-actions"><button class="btn ghost" data-act="reset-attrs">${esc(T('Undo'))}</button></div>
    <div class="rows">${m.attributes.filter(a => a.safe).map(row).join('')}</div>
    <h3 class="group-title">${esc(T('Not yet'))}</h3>
    <p class="label">${esc(T('These also set your health, FP and stamina, which the save keeps apart.'))}</p>
    <div class="rows">${m.attributes.filter(a => !a.safe).map(row).join('')}</div>`;
}

const fold = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

function panelItems() {
  const m = state.model, f = state.find, q = fold(f.q.trim());
  const head = `<div class="panel-head"><h2>${esc(T('Items'))}</h2><span class="sign warn">${esc(T('Tested on PS5 with Smithing Stone [1]'))}</span></div>`;
  if (!m.itemsOk) return `${head}<p class="panel-intro">${esc(T('Savesmith can’t add items to this character: its inventory isn’t laid out as expected.'))}</p>`;
  const hits = m.goods.filter(g => (!f.cat || g.cat === f.cat) && (!q || fold(g.name).includes(q) || fold(I18N.item(g.name)).includes(q)));
  const added = Object.keys(state.changes.goods).length;
  const line = g => {
    const n = state.changes.goods[g.id] || 0, room = g.max - g.held, name = I18N.item(g.name);
    return `<div class="item${n ? ' added' : ''}"><span>${esc(name)}<br><small>${esc(g.held ? T('You carry {0} of {1}', g.held, g.max) : T('Up to {0}', g.max))}</small></span><span></span>
      <span class="stepper" role="group" aria-label="${esc(T('How many {0} to add', name))}">
        <button data-good="${g.id}:-1" aria-label="${esc(T('Fewer'))}"${n ? '' : ' disabled'}>−</button>
        <input class="input qty" id="good-${g.id}" data-goodin="${g.id}" inputmode="numeric" value="${n}" aria-label="${esc(T('How many {0} to add', name))}" autocomplete="off"${room > 0 ? '' : ' disabled'}>
        <button data-good="${g.id}:1" aria-label="${esc(T('More'))}"${n < room ? '' : ' disabled'}>+</button></span></div>`;
  };
  return `${head}
    <p class="panel-intro">${esc(T('Choose how many to add. The limits here are Savesmith’s own, on the safe side; the game may let you carry more.'))}</p>
    <div class="search">
      <input class="input" id="good-q" type="search" value="${esc(f.q)}" placeholder="${esc(T('Search an item'))}" aria-label="${esc(T('Search an item'))}" autocomplete="off">
      <select class="input" id="good-c" aria-label="${esc(T('Category'))}"><option value="">${esc(T('Every category'))}</option>${m.categories.map(c => `<option value="${esc(c)}"${c === f.cat ? ' selected' : ''}>${esc(T(c))}</option>`).join('')}</select>
      ${added ? `<button class="btn ghost" data-act="reset-goods">${esc(T('Undo'))}</button>` : ''}
    </div>
    ${hits.length ? `<div class="list" id="goods">${hits.map(line).join('')}</div>` : `<div class="empty">${esc(T('No item matches. Try another name or category.'))}</div>`}`;
}

const saveLabel = s => T('{0}, level {1}', s.name, s.level);
const VIEWS = { saves: viewSaves, editor: viewEditor };
function langChanged() {}

/* ---------- events */
// the list keeps its place when the page is drawn again
function redraw() { const y = $('#goods')?.scrollTop; draw(); if (y && $('#goods')) $('#goods').scrollTop = y; }

document.addEventListener('input', e => {
  if (e.target.id === 'good-q') { state.find.q = e.target.value; draw(); }
});
document.addEventListener('change', e => {
  const t = e.target, v = parseNumber(t.value), n = Number.isFinite(v) ? v : 0;
  if (t.id === 'r-in') { if (Number.isFinite(v)) setRunes(v); draw(); }
  else if (t.id === 'good-c') { state.find.cat = t.value; draw(); }
  else if (t.dataset.attrin) { setAttr(t.dataset.attrin, Math.round(n)); draw(); }
  else if (t.dataset.goodin) { setGood(t.dataset.goodin, n); redraw(); }
});
document.addEventListener('click', e => {
  const t = e.target.closest('button');
  if (!t || t.closest('dialog')) return;
  const d = t.dataset, c = state.changes;
  if (d.runes) { setRunes((c.runes ?? state.model.runes) + +d.runes); return draw(); }
  if (d.attr) { const [name, step] = d.attr.split(':'), a = state.model.attributes.find(x => x.name === name); setAttr(name, (c.attributes[name] ?? a.level) + +step); return draw(); }
  if (d.good) { const [id, step] = d.good.split(':'); setGood(id, (c.goods[id] || 0) + +step); return redraw(); }
  if (d.act === 'reset-attrs') { c.attributes = {}; return draw(); }
  if (d.act === 'reset-goods') { c.goods = {}; return draw(); }
});

start();
