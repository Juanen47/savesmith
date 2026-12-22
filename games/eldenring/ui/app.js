'use strict';
/* The Elden Ring editor. core/ui/shared.js, loaded before it, has the connection to the PS5, the downloads and the frame
   of the page. A "save" here is a character: the PS5 keeps them all in one file. */

const MAX_ATTR = 99;
const ICONS = {
  runes: '<circle cx="12" cy="9" r="5.5"/><path d="M12 14.5V21M8.5 18h7M12 6.5v5M9.8 9h4.4"/>',
  attrs: '<path d="M4 20 20 4M14 4h6v6M7 13l4 4M5 15l4 4"/>',
  items: '<path d="M12 3 5 9l3 11h8l3-11zM5 9h14M12 3l-2.5 6L12 20l2.5-11z"/>',
  flasks: '<path d="M10 3h4M10.5 3v5L7 13a5 5 0 0 0 4 8h2a5 5 0 0 0 4-8l-3.5-5V3M7 14.5h10"/>',
  gear: '<path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z"/><path d="M12 7v9M9 10h6"/>',
  world: '<path d="M9 4 3 6.5v13L9 17l6 2.5 6-2.5V4l-6 2.5zM9 4v13M15 6.5v13"/>',
};
const icon = k => `<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[k]}</svg>`;

const state = {
  zips: [], zip: null, saves: [], save: null, model: null,
  view: 'connect', tab: 'runes', result: null, busy: false, flow: null, showLog: false, openedTask: null,
  changes: null, find: { flasks: { q: '', cat: '' }, items: { q: '', cat: '' }, gear: { q: '', cat: '' } },
};
resetChanges();

/* ---------- changes: items is {ID: how many to add}; map and graces list what to unlock */
function resetChanges() { state.changes = { runes: null, attributes: {}, items: {}, upgraded: false, map: [], graces: [] }; }
const item = id => state.model.items.find(i => i.id === +id);
const tabOf = i => state.model.categories.find(c => c.name === i.cat).tab;
// the categories of a tab as the page shows them, armour as one; each can be added whole
const GROUPS = {
  gear: [['Weapons', ['Weapons']], ['Shields and torches', ['Shields and torches']], ['Bows, staves and seals', ['Bows, staves and seals']],
    ['Armour', ['Head', 'Chest', 'Arms', 'Legs']], ['Talismans', ['Talismans']], ['Ashes of war', ['Ashes of war']],
    ['Sorceries', ['Sorceries']], ['Incantations', ['Incantations']], ['Spirit ashes', ['Spirit ashes']]],
  items: ['Smithing stones', 'Gloveworts', 'Crafting materials', 'Consumables', 'Throwables', 'Greases', 'Golden runes', 'Arrows and bolts', 'Crystal tears'].map(c => [c, [c]]),
};
// equipment is missing if there is no copy, or none fully upgraded when that is what the player asked for
const missing = (i, gear) => i.held < i.max && (!gear || !i.held || (state.changes.upgraded && !!i.up && !i.topped));
const added = tab => state.model.items.filter(i => state.changes.items[i.id] && tabOf(i) === tab);
const MAPS = { base: 'Lands Between', shadow: 'Land of Shadow' };
const MANY = 12, SHOWN = 150;
const newLevel = m => m.level + m.attributes.reduce((n, a) => n + (state.changes.attributes[a.name] ?? a.level) - a.level, 0);

function changeList() {
  const c = state.changes, m = state.model, out = [];
  if (!m) return out;
  if (c.runes !== null) out.push(T('Runes: {0} → {1}', fmtN(m.runes), fmtN(c.runes)));
  for (const a of m.attributes) if (c.attributes[a.name] !== undefined) out.push(T('{0}: level {1} → {2}', T(a.label), a.level, c.attributes[a.name]));
  for (const { name } of m.categories) {
    const items = m.items.filter(i => i.cat === name && c.items[i.id]);
    if (items.length > MANY) out.push(T('Add {0}', `${T(name)}: ${T('{0} different items', items.length)}`));
    else for (const i of items) out.push(T('Add {0}', `${I18N.item(i.name)}${i.up && c.upgraded ? ` +${i.up}` : ''} ×${c.items[i.id]}`));
  }
  for (const k of c.map) out.push(k === 'fog' ? T('Clear the fog') : T('Unlock the map: {0}', T(MAPS[k])));
  if (c.graces.length > MANY) out.push(T('Unlock the sites of grace of {0} regions', c.graces.length));
  else for (const g of c.graces) out.push(T('Unlock the sites of grace: {0}', T(g)));
  return out;
}
function tabCount(tab) {
  const c = state.changes;
  return { runes: c.runes !== null ? 1 : 0, attrs: Object.keys(c.attributes).length, items: added('items').length, flasks: added('flasks').length, gear: added('gear').length, world: c.map.length + c.graces.length }[tab];
}
function payload() {
  const c = state.changes;
  return { runes: c.runes, attributes: { ...c.attributes }, map: c.map, graces: c.graces,
    items: Object.entries(c.items).map(([id, amount]) => ({ id: +id, amount, upgraded: c.upgraded })) };
}
function setRunes(v) {
  const m = state.model, n = Math.max(0, Math.min(m.runesMax, Math.round(v)));
  state.changes.runes = n === m.runes ? null : n;
}
function setAttr(name, v) {
  const a = state.model.attributes.find(x => x.name === name), n = Math.max(a.level, Math.min(MAX_ATTR, v));
  if (n === a.level) delete state.changes.attributes[name]; else state.changes.attributes[name] = n;
}
function setItem(id, n) {
  const i = item(id), v = Math.max(0, Math.min(i.max - i.held, Math.round(n) || 0));
  if (v) state.changes.items[id] = v; else delete state.changes.items[id];
}
const flip = (list, k) => (list.includes(k) ? list.filter(x => x !== k) : [...list, k]);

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
      ${task('items', T('Items'), T('Smithing stones, gloveworts, materials, consumables, golden runes, arrows and crystal tears.'), T('{0} to choose from', m.items.filter(i => tabOf(i) === 'items').length))}
      ${task('flasks', T('Flasks and slots'), T('Flasks to 14 charges and +12, slots for spells and talismans, and the blessings of the expansion.'), m.flask ? T('Now {0} charges, +{1}', m.flask.charges, m.flask.level) : '')}
      ${task('gear', T('Equipment'), T('Weapons, armour, talismans, ashes of war, spells and spirit ashes.'), T('{0} to choose from', m.items.filter(i => tabOf(i) === 'gear').length))}
      ${task('world', T('Map and graces'), T('The whole map and the sites of grace to travel to.'), m.world ? T('{0} of {1} sites of grace', m.world.graces.reduce((n, g) => n + g.on, 0), m.world.graces.reduce((n, g) => n + g.total, 0)) : '')}
    </div>
    <div class="note"><strong>${esc(T('Play offline'))}</strong><p>${esc(T('Going online with an edited save can get your account banned. In the game: System › Network › Launch Setting › Play Offline.'))}</p></div>`;
  return `
    <div class="eyebrow"><span class="pill">${esc(T('Level {0}', cur.level))}</span><span>${esc(T(cur.class))}</span>
      <button class="btn small ghost" data-act="zips">${esc(T('Change save'))}</button></div>
    <h1 class="hero-title" data-no-i18n>${esc(cur.name)}</h1>
    <p class="lead">${m ? T('{0} and {1} played.', `<span class="money">${esc(T('{0} runes', fmtN(m.runes)))}</span>`, esc(played(cur.hours))) : ''}</p>
    <div class="strip" role="group" aria-label="${esc(T('Characters'))}">${state.saves.map(characterCard).join('')}</div>${tasks}`;
}

const TABS = [['runes', 'Runes'], ['attrs', 'Attributes'], ['flasks', 'Flasks and slots'], ['items', 'Items'], ['gear', 'Equipment'], ['world', 'Map and graces']];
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
    ${{ runes: panelRunes, attrs: panelAttrs, flasks: () => panelItems('flasks'), items: () => panelItems('items'), gear: () => panelItems('gear'), world: panelWorld }[state.tab]()}`;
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
          <button class="btn small" data-act="max-runes">${esc(T('Maximum'))}</button>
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

// what the list of a tab shows: everything that matches the search and the category
function hits(tab) {
  const f = state.find[tab], q = fold(f.q.trim());
  return state.model.items.filter(i => tabOf(i) === tab && (!f.cat || i.cat === f.cat) && (!q || fold(i.name).includes(q) || fold(I18N.item(i.name)).includes(q)));
}
const wrongLayout = () => `<p class="panel-intro">${esc(T('Savesmith can’t change this in this character: its data isn’t laid out as expected.'))}</p>`;

function groupRows(tab) {
  const gear = tab === 'gear', c = state.changes;
  return GROUPS[tab].map(([name, cats]) => {
    const all = state.model.items.filter(i => cats.includes(i.cat)), left = all.filter(i => missing(i, gear)), on = left.length && left.every(i => c.items[i.id]);
    const note = gear ? T('You have {0} of {1}', all.length - left.length, all.length) : T('{0} of {1} at the maximum', all.length - left.length, all.length);
    return `<div class="row${on ? ' changed' : ''}" style="grid-template-columns:1fr auto"><span class="name">${esc(T(name))}<small>${esc(note)}</small></span>
      ${left.length ? `<button class="btn small${on ? '' : ' ghost'}" data-group="${esc(name)}" aria-pressed="${!!on}" aria-label="${esc(on ? T('Will be added: {0}', T(name)) : T('Add all: {0}', T(name)))}">${esc(on ? T('Will be added') : T('Add all ({0})', left.length))}</button>` : `<span class="label">${esc(T('Complete'))}</span>`}</div>`;
  }).join('');
}

function panelItems(tab) {
  const m = state.model, f = state.find[tab], gear = tab === 'gear', flasks = tab === 'flasks', c = state.changes;
  const head = `<div class="panel-head"><h2>${esc(T(gear ? 'Equipment' : flasks ? 'Flasks and slots' : 'Items'))}</h2>${tested()}</div>`;
  if (!m.itemsOk) return head + wrongLayout();
  const found = hits(tab), room = found.filter(i => missing(i, gear));
  const line = i => {
    const n = c.items[i.id] || 0, left = i.max - i.held, name = I18N.item(i.name) + (i.up && c.upgraded ? ` +${i.up}` : '');
    return `<div class="item${n ? ' added' : ''}"><span>${esc(name)}<br><small>${esc(flasks && i.held >= i.max ? T('You need no more') : i.held ? T('You carry {0} of {1}', fmtN(i.held), fmtN(i.max)) : T('Up to {0}', fmtN(i.max)))}</small></span><span></span>
      <span class="stepper" role="group" aria-label="${esc(T('How many {0} to add', name))}">
        <button data-item="${i.id}:-1" aria-label="${esc(T('Fewer'))}"${n ? '' : ' disabled'}>−</button>
        <input class="input qty" id="item-${i.id}" data-itemin="${i.id}" inputmode="numeric" value="${n}" aria-label="${esc(T('How many {0} to add', name))}" autocomplete="off"${left > 0 ? '' : ' disabled'}>
        <button data-item="${i.id}:1" aria-label="${esc(T('More'))}"${n < left ? '' : ' disabled'}>+</button></span></div>`;
  };
  return `${head}
    <p class="panel-intro">${esc(flasks ? T('Seeds and tears are spent in the game: rest at a site of grace and choose Flasks. Memory stones (one more spell slot each) and talisman pouches work just by having them.') : gear ? T('Choose what to add. It goes to your inventory, ready to equip.') : T('Choose how many to add. The limits are the game’s own, except throwables, which stop at 10. Crystal tears need the Flask of Wondrous Physick.'))}</p>
    ${flasks ? '' : `<h3 class="group-title">${esc(T('By category'))}</h3><div class="rows">${groupRows(tab)}</div>
    <h3 class="group-title">${esc(T('One by one'))}</h3><div class="search">
      <input class="input" id="find-q" type="search" value="${esc(f.q)}" placeholder="${esc(T('Search an item'))}" aria-label="${esc(T('Search an item'))}" autocomplete="off">
      <select class="input" id="find-c" aria-label="${esc(T('Category'))}"><option value="">${esc(T('Every category'))}</option>${m.categories.filter(x => x.tab === tab).map(x => `<option value="${esc(x.name)}"${x.name === f.cat ? ' selected' : ''}>${esc(T(x.name))}</option>`).join('')}</select>
    </div>`}
    <div class="levels-actions">
      <button class="btn" data-act="all"${room.length ? '' : ' disabled'}>${esc(gear ? T('One of each ({0})', room.length) : T('All to the maximum ({0})', room.length))}</button>
      ${gear ? `<button class="btn ghost" data-act="upgraded" aria-pressed="${c.upgraded}">${esc(c.upgraded ? T('Weapons and spirits: fully upgraded') : T('Weapons and spirits: not upgraded'))}</button>` : ''}
      ${added(tab).length ? `<button class="btn ghost" data-act="reset-items">${esc(T('Undo'))}</button>` : ''}
    </div>
    ${found.length ? `<div class="list" id="items">${found.slice(0, SHOWN).map(line).join('')}</div>` : `<div class="empty">${esc(T('No item matches. Try another name or category.'))}</div>`}
    ${flasks ? `<div class="note"><strong>${esc(T('About the blessings'))}</strong><p>${esc(T('Scadutree Fragments and Revered Spirit Ashes need Shadow of the Erdtree and are spent at a site of grace in the Land of Shadow. Savesmith doesn’t know how many you have already spent: any left over do nothing.'))}</p></div>` : ''}
    ${found.length > SHOWN ? `<p class="label">${esc(T('Showing {0} of {1}. Search or choose a category to see the rest.', SHOWN, found.length))}</p>` : ''}`;
}

function panelWorld() {
  const m = state.model, w = m.world, c = state.changes;
  const head = `<div class="panel-head"><h2>${esc(T('Map and graces'))}</h2>${tested()}</div>`;
  if (!w) return head + wrongLayout();
  const row = (attr, name, note, done, on) => `<div class="row${on ? ' changed' : ''}" style="grid-template-columns:1fr auto"><span class="name">${esc(name)}<small>${esc(note)}</small></span>
    ${done ? `<span class="label">${esc(T('Unlocked'))}</span>` : `<button class="btn small${on ? '' : ' ghost'}" ${attr} aria-pressed="${on}">${esc(on ? T('Will be unlocked') : T('Unlock'))}</button>`}</div>`;
  const maps = [['base', T(MAPS.base), T('Surface and underground, with its 19 map fragments')],
    ['shadow', T(MAPS.shadow), T('Shadow of the Erdtree, with its 5 map fragments')],
    ['fog', T('Clear the fog'), T('Shows every area as if you had been there.')]]
    .map(([k, name, note]) => row(`data-map="${k}"`, name, note, w.map[k], c.map.includes(k))).join('');
  const graces = shadow => w.graces.filter(g => g.shadow === shadow).map(g => row(`data-grace="${esc(g.name)}"`, T(g.name), T('{0} of {1} sites of grace', g.on, g.total), g.on === g.total, c.graces.includes(g.name))).join('');
  const group = shadow => `<h3 class="group-title">${esc(T('Sites of grace: {0}', T(MAPS[shadow ? 'shadow' : 'base'])))}</h3>
    ${shadow ? `<p class="label">${esc(T('Only if you own Shadow of the Erdtree: without it, travelling there can leave the game loading forever.'))}</p>` : ''}
    <div class="levels-actions"><button class="btn" data-graces="${shadow}">${esc(T('Every region'))}</button></div>
    <div class="rows">${graces(shadow)}</div>`;
  return `${head}
    <p class="panel-intro">${esc(T('Unlocking is one-way: Savesmith can’t lock them again. Keep your downloaded copy to go back.'))}</p>
    ${c.map.length + c.graces.length ? `<div class="levels-actions"><button class="btn ghost" data-act="reset-world">${esc(T('Undo'))}</button></div>` : ''}
    <h3 class="group-title">${esc(T('Map'))}</h3><div class="rows">${maps}</div>
    <div class="note"><strong>${esc(T('Left out so the story isn’t broken'))}</strong><p>${esc(T('Gatefront, where Melina gives you Torrent; the Roundtable Hold; the graces of bosses, and the Ashen Capital. You get them by playing.'))}</p></div>
    ${group(false)}${group(true)}`;
}

const saveLabel = s => T('{0}, level {1}', s.name, s.level);
const VIEWS = { saves: viewSaves, editor: viewEditor };
function langChanged() {}

/* ---------- events */
// the list keeps its place when the page is drawn again
function redraw() { const y = $('#items')?.scrollTop; draw(); if (y && $('#items')) $('#items').scrollTop = y; }

document.addEventListener('input', e => {
  if (e.target.id === 'find-q') { state.find[state.tab].q = e.target.value; draw(); }
});
document.addEventListener('change', e => {
  const t = e.target, v = parseNumber(t.value), n = Number.isFinite(v) ? v : 0;
  if (t.id === 'r-in') { if (Number.isFinite(v)) setRunes(v); draw(); }
  else if (t.id === 'find-c') { state.find[state.tab].cat = t.value; draw(); }
  else if (t.dataset.attrin) { setAttr(t.dataset.attrin, Math.round(n)); draw(); }
  else if (t.dataset.itemin) { setItem(t.dataset.itemin, n); redraw(); }
});
document.addEventListener('click', e => {
  const t = e.target.closest('button');
  if (!t || t.closest('dialog')) return;
  const d = t.dataset, c = state.changes;
  if (d.runes) { setRunes((c.runes ?? state.model.runes) + +d.runes); return draw(); }
  if (d.attr) { const [name, step] = d.attr.split(':'), a = state.model.attributes.find(x => x.name === name); setAttr(name, (c.attributes[name] ?? a.level) + +step); return draw(); }
  if (d.item) { const [id, step] = d.item.split(':'); setItem(id, (c.items[id] || 0) + +step); return redraw(); }
  if (d.map) { c.map = flip(c.map, d.map); return draw(); }
  if (d.grace) { c.graces = flip(c.graces, d.grace); return draw(); }
  if (d.graces) {
    const some = state.model.world.graces.filter(g => String(g.shadow) === d.graces && g.on < g.total).map(g => g.name);
    c.graces = [...new Set([...c.graces, ...some])];
    return draw();
  }
  if (d.group) {
    const gear = state.tab === 'gear', cats = GROUPS[state.tab].find(g => g[0] === d.group)[1];
    const left = state.model.items.filter(i => cats.includes(i.cat) && missing(i, gear)), on = left.every(i => c.items[i.id]);
    for (const i of left) setItem(i.id, on ? 0 : gear ? 1 : i.max);
    return redraw();
  }
  if (d.act === 'max-runes') { setRunes(state.model.runesMax); return draw(); }
  if (d.act === 'upgraded') { c.upgraded = !c.upgraded; return redraw(); }
  if (d.act === 'all') {
    const gear = state.tab === 'gear';
    for (const i of hits(state.tab)) if (!gear) setItem(i.id, i.max); else if (missing(i, true) && !c.items[i.id]) setItem(i.id, 1);
    return redraw();
  }
  if (d.act === 'reset-world') { c.map = []; c.graces = []; return draw(); }
  if (d.act === 'reset-attrs') { c.attributes = {}; return draw(); }
  if (d.act === 'reset-items') { for (const i of added(state.tab)) delete c.items[i.id]; return draw(); }
});

start();
