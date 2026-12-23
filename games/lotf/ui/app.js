'use strict';
/* The Lords of the Fallen editor. core/ui/shared.js, loaded before it, has the connection to the PS5, the downloads and
   the frame of the page. A "save" here is a character: the game keeps three copies of each and Savesmith edits them all. */

const ICONS = {
  vigor: '<path d="M12 3c1 4 5 5.5 5 10.5a5 5 0 0 1-10 0C7 11 9 10 9 7.5c1.5.5 2.5 2 2.5 3.5C13 9 13 6 12 3z"/>',
  attrs: '<path d="M4 20 20 4M14 4h6v6M7 13l4 4M5 15l4 4"/>',
  trophies: '<path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8"/>',
  gear: '<path d="M14.5 3H21v6.500L10 20l-6-6zM4 20l3-3"/>',
  items: '<path d="M12 3 5 9l3 11h8l3-11zM5 9h14M12 3l-2.5 6L12 20l2.5-11z"/>',
};
const icon = k => `<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[k]}</svg>`;

const state = {
  zips: [], zip: null, saves: [], save: null, model: null,
  view: 'connect', tab: 'vigor', result: null, busy: false, flow: null, showLog: false, openedTask: null, changes: null,
};
resetChanges();

/* ---------- changes */
function resetChanges() { state.changes = { vigor: null, gear: [], upgraded: true, attributes: {}, build: false, fragments: null, trophies: [] }; }
function changeList() {
  const m = state.model, v = state.changes.vigor;
  const out = m && v !== null ? [T('Vigor: {0} → {1}', fmtN(m.vigor), fmtN(v))] : [];
  if (m?.gear) for (const [name, tab] of KINDS) {
    const n = m.gear.filter(g => kind(g) === tab && state.changes.gear.includes(g.id)).length;
    if (n) out.push(T(tab === 'weapons' && state.changes.upgraded ? '{0} to add, fully upgraded: {1}' : '{0} to add: {1}', T(name), fmtN(n)));
  }
  const c = state.changes;
  if (!m) return out;
  if (c.build) out.push(T('Best build put on, with every attribute at {0}', m.attributeMax));
  for (const [k, name] of ATTRS) if (k in c.attributes && !c.build) out.push(`${T(name)}: ${m.attributes[k]} → ${c.attributes[k]}`);
  if (c.fragments !== null) out.push(T('Saintly Quintessence: {0} → {1}', m.fragments, c.fragments));
  if (c.trophies.length) out.push(T('Trophies the game will give: {0}', c.trophies.map(id => (id === 'bosses' ? T('Bosses, Fallen and Utmost Insight') : T(m.trophies.list.find(t => t.id === id).name))).join(', ')));
  return out;
}
const ATTRS = [['strength', 'Strength'], ['agility', 'Agility'], ['endurance', 'Endurance'], ['vitality', 'Vitality'], ['radiance', 'Radiance'], ['inferno', 'Inferno']];
const tabCount = tab => { const c = state.changes; return { vigor: +(c.vigor !== null), gear: c.gear.length, attrs: Object.keys(c.attributes).length + c.build, items: +(c.fragments !== null), trophies: c.trophies.length }[tab] || 0; };
const payload = () => ({ ...state.changes });
const KINDS = [['Weapons and shields', 'weapons'], ['Armour', 'armour']];
const ARMOUR = ['Head', 'Chest', 'Arms', 'Legs'];
const kind = g => (ARMOUR.includes(g.category) ? 'armour' : 'weapons');
function setGear(ids, on) {
  const now = new Set(state.changes.gear);
  ids.forEach(id => now[on ? 'add' : 'delete'](id));
  state.changes.gear = [...now];
}
function setVigor(v) {
  const m = state.model, n = Math.max(0, Math.min(m.vigorMax, Math.round(v)));
  state.changes.vigor = n === m.vigor ? null : n;
}

/* ---------- views */
const played = h => (h < 1 ? T('{0} min', Math.round(h * 60)) : T('{0} h', fmtN(h, 1)));

function characterCard(s) {
  return `<button class="save-card" data-save="${esc(s.save)}" aria-pressed="${s.save === state.save}">
    ${s.ok ? `<span class="pill">${esc(T('Level {0}', s.level))}</span>` : ''}
    <span class="place" data-no-i18n>${esc(s.name)}</span>
    ${s.ok ? `<small>${esc(played(s.hours))}</small>` : ''}
  </button>`;
}

function viewSaves() {
  setStep(state.model ? 3 : 2);
  const cur = state.saves.find(s => s.save === state.save), m = state.model;
  if (!cur) return `<h1 class="hero-title">${esc(T('No characters'))}</h1><p class="lead">${esc(T('This save has no character yet. Create one in the game, save and download it again.'))}</p>`;
  const ready = m && !m.problems.length;
  const tasks = !m ? `<p class="loading">${esc(T('Reading the character…'))}</p>`
    : !ready ? `<div class="note"><strong>${esc(T('Savesmith can’t edit this character'))}</strong><p>${esc(T('Its data doesn’t match what Savesmith expects, so it leaves the character alone rather than risk damaging it.'))}</p></div>`
    : `<h2 class="section-title">${esc(T('What do you want to change?'))}</h2><div class="tasks">
      ${task('vigor', T('Vigor'), T('What you spend to level up, upgrade and buy.'), T('Now {0}', `<span class="money">${fmtN(m.vigor)}</span>`))}
      ${m.trophies ? task('trophies', T('Trophies'), T('What you still need, and what can be missed.'), esc(T('{0} of {1}', ...trophyCount()))) : ''}
      ${m.attributes ? task('attrs', T('Attributes and best build'), T('Raise each attribute, or put on the build with the most damage in one go.'), esc(T('Level {0}', m.level))) : ''}
      ${m.gear ? task('gear', T('Weapons and armour'), T('One by one or whole categories. They count for the trophies.'), esc(T('{0} of {1}', m.gear.filter(g => g.held).length, m.gear.length))) : ''}
      ${m.fragments === null ? '' : task('items', T('Sanguinarix'), T('The fragments that upgrade your healing.'), esc(T('You have {0}', m.fragments)))}
    </div>
    <div class="note"><strong>${esc(T('Play offline'))}</strong><p>${esc(T('Going online with an edited save can get your account penalised, and it spoils the game for others. Disconnect the PS5 from the internet before you play with it.'))}</p></div>`;
  return `
    <div class="eyebrow">${cur.ok ? `<span class="pill">${esc(T('Level {0}', cur.level))}</span>` : ''}
      <button class="btn small ghost" data-act="zips">${esc(T('Change save'))}</button></div>
    <h1 class="hero-title" data-no-i18n>${esc(cur.name)}</h1>
    <p class="lead">${ready ? T('{0} and {1} played.', `<span class="money">${esc(T('{0} vigor', fmtN(m.vigor)))}</span>`, esc(played(cur.hours))) : ''}</p>
    <div class="strip" role="group" aria-label="${esc(T('Characters'))}">${state.saves.map(characterCard).join('')}</div>${tasks}`;
}

function viewEditor() {
  setStep(3);
  const cur = state.saves.find(s => s.save === state.save), m = state.model;
  return `
    <div class="crumbs"><button class="btn small ghost back" data-act="tasks">‹ ${esc(T('All tasks'))}</button>
      <strong data-no-i18n>${esc(cur.name)}</strong><span>${esc(T('Level {0}', m.level))}</span></div>
    ${state.tab === 'trophies' && m.trophies ? panelTrophies() : state.tab === 'gear' && m.gear ? panelGear() : state.tab === 'attrs' && m.attributes ? panelAttrs() : state.tab === 'items' && m.fragments !== null ? panelFragments() : panelVigor()}`;
}

function panelVigor() {
  const m = state.model;
  const v = state.changes.vigor ?? m.vigor, changed = state.changes.vigor !== null;
  return `
    <div class="panel-head"><h2>${esc(T('Vigor'))}</h2><span class="sign ok">${esc(T('Tested on PS5'))}</span></div>
    <p class="panel-intro">${esc(T('Change the vigor you carry. If you die, you drop it as usual.'))}</p>
    <div class="purse">
      <div class="coin"><small>${esc(T('You carry'))}</small><span class="big">${fmtN(v)}</span><small>${esc(T('vigor'))}</small></div>
      <div class="card${changed ? ' changed' : ''}">
        <div class="label">${T('In the save now: {0}', `<span class="money">${fmtN(m.vigor)}</span>`)}</div>
        <div class="field">
          <label class="label" for="v-in" style="width:100%">${esc(T('Vigor'))}</label>
          <input class="input" id="v-in" inputmode="numeric" value="${esc(fmtN(v))}" autocomplete="off">
          ${[1000, 10000, 100000].map(n => `<button class="btn small" data-vigor="${n}">+${fmtN(n)}</button>`).join('')}
        </div>
        ${changed ? `<p class="was">${esc(T('Changed. Save your changes to keep it.'))}</p>` : ''}
      </div>
    </div>
    <div class="note"><strong>${esc(T('Start small'))}</strong><p>${esc(T('Only 10,000 vigor has been tested on a PS5. Savesmith takes much more, but the game’s own limit isn’t known.'))}</p></div>`;
}

/* ---------- attributes, the best build and the Sanguinarix */
const BUILD = [['Weapons', 'Nohuta Ritual Hammer +10, Queen’s Head Hammer +10'], ['Armour', 'Ardent Penitent Head Cage, Veteran of the Veil Warplate, Gauntlets, Greaves'],
  ['Rings and pendant', 'Grayson’s Ring, Ring of Night’s Fire, Faceless Carving']];
function setAttr(k, v) {
  const m = state.model, n = Math.max(1, Math.min(m.attributeMax, Math.round(v)));
  if (n === m.attributes[k]) delete state.changes.attributes[k]; else state.changes.attributes[k] = n;
}
function panelAttrs() {
  const m = state.model, c = state.changes, now = k => (c.build ? m.attributeMax : c.attributes[k] ?? m.attributes[k]);
  const level = m.level + ATTRS.reduce((n, [k]) => n + now(k) - m.attributes[k], 0);
  return `
    <div class="panel-head"><h2>${esc(T('Attributes and best build'))}</h2><span class="sign ok">${esc(T('Tested on PS5'))}</span></div>
    <p class="panel-intro">${esc(T('Each point counts as a level, as in the game. Reaching level 100 gives the Seasoned trophy, and it can’t be taken back.'))}</p>
    <div class="card${c.build ? ' changed' : ''}">
      <h3 style="margin-top:0">${esc(T('Best build in one click'))}</h3>
      <p><span class="sign warn">${esc(T('Putting it on: tested on PS5 only with the rings'))}</span></p>
      <p>${esc(T('The two weapons with the highest damage and the armour with the most defence, put on, and every attribute at {0}. It adds what you don’t have.', m.attributeMax))}</p>
      <dl>${BUILD.map(([k, v]) => `<dt><strong>${esc(T(k))}</strong></dt><dd style="margin:0 0 8px" data-no-i18n>${esc(v)}</dd>`).join('')}</dl>
      <p class="label">${esc(T('Your dodge will be slow, as it weighs a lot. Runes aren’t included: fit Ixon, Mhakev and Shon in the first hammer and Dimexus, Hilvit and Tianarx in the second at the blacksmith.'))}</p>
      ${m.build && !c.build ? `<p><span class="sign ok">${esc(T('You are wearing it'))}</span></p>` : ''}
      <button class="btn" data-act="build" aria-pressed="${c.build}">${esc(c.build ? T('Undo') : T('Put on the best build'))}</button>
    </div>
    <h3 class="group-title">${esc(T('Attributes'))} · ${esc(T('Level {0}', level))}</h3>
    <div class="rows">${ATTRS.map(([k, name]) => `<div class="row${now(k) !== m.attributes[k] ? ' changed' : ''}" style="grid-template-columns:1fr auto"><label class="name" for="a-${k}">${esc(T(name))}<small>${esc(T('In the save now: {0}', m.attributes[k]))}</small></label>
      <input class="input" style="width:90px" id="a-${k}" data-attr="${k}" inputmode="numeric" value="${now(k)}" autocomplete="off" ${c.build ? 'disabled' : ''}></div>`).join('')}</div>
    <div class="levels-actions" style="margin-top:16px"><button class="btn ghost" data-act="max-attrs" ${c.build ? 'disabled' : ''}>${esc(T('All at {0}', m.attributeMax))}</button></div>`;
}
function panelFragments() {
  const m = state.model, c = state.changes, n = c.fragments ?? m.fragments;
  return `
    <div class="panel-head"><h2>${esc(T('Sanguinarix'))}</h2><span class="sign ok">${esc(T('Tested on PS5'))}</span></div>
    <p class="panel-intro">${esc(T('Saintly Quintessences upgrade the Sanguinarix, your healing. Take them to Pieta in Skyrest Bridge.'))}</p>
    <div class="card coin${c.fragments !== null ? ' changed' : ''}">
      <p class="label">${esc(T('In the save now: {0}', m.fragments))}</p>
      <p><span class="big">${n}</span></p>
      <button class="btn" data-act="fragments" ${n >= m.fragmentMax ? 'disabled' : ''}>${esc(T('Give me the {0}', m.fragmentMax))}</button>
      ${c.fragments !== null ? `<button class="btn ghost" data-act="no-fragments">${esc(T('Undo'))}</button>` : ''}
    </div>
    <div class="note"><strong>${esc(T('It can give a trophy'))}</strong><p>${esc(T('With the {0}, Salvation in Blood popped as soon as the save was loaded. A trophy that pops can’t be taken back.', m.fragmentMax))}</p></div>`;
}

/* ---------- weapons and armour */
const SHOWN = 60;
const find = { q: '', cat: '' };
const plain = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f’']/g, '');

function panelGear() {
  const m = state.model, c = state.changes, chosen = new Set(c.gear);
  const left = m.gear.filter(g => !g.held);
  const groups = KINDS.map(([title, tab]) => {
    const all = m.gear.filter(g => kind(g) === tab), cats = [...new Set(all.map(g => g.category))];
    return `<h3 class="group-title">${esc(T(title))}</h3>
      <div class="rows">${cats.map(cat => {
    const of = all.filter(g => g.category === cat), free = of.filter(g => !g.held), on = free.length > 0 && free.every(g => chosen.has(g.id));
    return `<div class="row${on ? ' changed' : ''}" style="grid-template-columns:1fr auto"><span class="name">${esc(T(cat))}<small>${esc(T('You have {0} of {1}', of.length - free.length, of.length))}</small></span>
        ${free.length ? `<button class="btn small${on ? '' : ' ghost'}" data-cat="${esc(cat)}" aria-pressed="${on}">${esc(on ? T('Will be added') : T('Add all ({0})', free.length))}</button>` : `<span class="label">${esc(T('Complete'))}</span>`}</div>`;
  }).join('')}</div>`;
  }).join('');
  const q = plain(find.q), hits = m.gear.filter(g => (!find.cat || g.category === find.cat) && plain(g.name).includes(q));
  const line = g => {
    const on = chosen.has(g.id);
    return `<div class="row${on ? ' changed' : ''}" style="grid-template-columns:1fr auto"><span class="name"><span data-no-i18n>${esc(g.name)}</span>${on && g.up && c.upgraded ? ` +${g.up}` : ''}<small>${esc(T(g.category))}</small></span>
      ${g.held ? `<span class="label">${esc(T('You have it'))}</span>` : `<button class="btn small${on ? '' : ' ghost'}" data-gear="${esc(g.id)}" aria-pressed="${on}" aria-label="${esc(T('Add {0}', g.name))}">${esc(on ? T('Will be added') : T('Add'))}</button>`}</div>`;
  };
  return `
    <div class="panel-head"><h2>${esc(T('Weapons and armour'))}</h2><span class="sign ok">${esc(T('Tested on PS5'))}</span></div>
    <p class="panel-intro">${esc(T('They go to your inventory, one of each, ready to equip. You still need the attributes each weapon asks for.'))}</p>
    <div class="note"><strong>${esc(T('They count for the trophies'))}</strong><p>${esc(T('The game notes each piece for Weapon Collector and Ironclad when it loads the save, and a fully upgraded weapon gives Honed to Perfection. A trophy that pops can’t be taken back.'))}</p>
      <p>${esc(T('Tested with every piece at once: both trophies popped.'))}</p></div>
    <div class="levels-actions" style="margin-top:16px">
      <button class="btn" data-act="all-gear"${left.length > c.gear.length ? '' : ' disabled'}>${esc(T('One of each ({0})', left.length))}</button>
      <button class="btn ghost" data-act="upgraded" aria-pressed="${c.upgraded}">${esc(c.upgraded ? T('Weapons: fully upgraded') : T('Weapons: not upgraded'))}</button>
      ${c.gear.length ? `<button class="btn ghost" data-act="no-gear">${esc(T('Undo'))}</button>` : ''}
    </div>
    ${groups}
    <h3 class="group-title">${esc(T('One by one'))}</h3>
    <p class="label">${esc(T('Names are in English, as in the game’s English version.'))}</p>
    <div class="search">
      <input class="input" id="find-q" type="search" value="${esc(find.q)}" placeholder="${esc(T('Search an item'))}" aria-label="${esc(T('Search an item'))}" autocomplete="off">
      <select class="input" id="find-c" aria-label="${esc(T('Category'))}"><option value="">${esc(T('Every category'))}</option>${[...new Set(m.gear.map(g => g.category))].map(x => `<option value="${esc(x)}"${x === find.cat ? ' selected' : ''}>${esc(T(x))}</option>`).join('')}</select>
    </div>
    ${hits.length ? `<div class="rows" id="gear-list">${hits.slice(0, SHOWN).map(line).join('')}</div>` : `<div class="empty">${esc(T('No item matches. Try another name or category.'))}</div>`}
    ${hits.length > SHOWN ? `<p class="label">${esc(T('Showing {0} of {1}. Search or choose a category to see the rest.', SHOWN, hits.length))}</p>` : ''}`;
}

/* ---------- trophies: a guide, and the ones the game gives on loading the save, after accepting the risks. The ones the save doesn't show are ticked by hand and
   remembered by this browser: trophies belong to the PSN account, so the ticks are the same for every character. */
const TICKS = 'savesmith-lotf-trophies';
const ticked = new Set((() => { try { return JSON.parse(localStorage.getItem(TICKS)) || []; } catch { return []; } })());
const openGroups = new Set(['ending']);
let riskAccepted = false;
const markButton = (id, label) => { const on = state.changes.trophies.includes(id); return `<p><button class="btn small${on ? '' : ' ghost'}" style="white-space:normal;text-align:left" data-mark="${id}" aria-pressed="${on}" ${riskAccepted ? '' : 'disabled'}>${esc(on ? T('The game will give it. Undo') : label)}</button></p>`; };
let hideDone = false;
const GROUPS = [
  ['ending', 'Endings', 'One ending per playthrough, all three with the same character.'],
  ['quest', 'Characters’ quests', 'Most of them fail if you go too far in the story.'],
  ['collect', 'Collections', 'They add up from one playthrough to the next with the same character.'],
  ['boss', 'Bosses', ''],
  ['any', 'At any time', ''],
  ['online', 'Online', 'They need other players. Don’t do them with an edited save.'],
  ['extra', 'Not needed for the platinum', 'They came in later updates.'],
];
const RISKS = [
  'A trophy that pops can’t be taken back, not even with your old save.',
  'Trophies that pop together have almost the same time, and anyone who looks at your profile can see it.',
  'It can go against the PlayStation rules, and Sony could penalise your account. Trophy sites can remove you from their rankings.',
  'Online trophies aren’t offered: they involve other players and are the ones most likely to cause trouble.',
];
const hasTrophy = t => t.have === true || ticked.has(t.id);
function trophyCount() {
  const l = state.model.trophies.list.filter(t => t.group !== 'extra');
  return [l.filter(hasTrophy).length, l.length];
}

function trophyRow(t) {
  const tags = [t.missable ? T('Can be missed') : '', t.online ? T('Online') : ''].filter(Boolean);
  const count = t.count === null ? '' : t.id === '058' ? T('You are at level {0} of {1}', fmtN(t.count), fmtN(t.of))
    : t.of ? T('{0} so far. The guide lists {1}.', fmtN(t.count), fmtN(t.of)) : T('{0} so far', fmtN(t.count));
  return `<li class="trophy${hasTrophy(t) ? ' have' : ''}">
    <input type="checkbox" id="t-${t.id}" data-tick="${t.id}" ${hasTrophy(t) ? 'checked' : ''} ${t.have ? 'disabled' : ''}>
    <div><label for="t-${t.id}">${esc(T(t.name))}</label>
      ${tags.length ? `<span class="tags">${esc(tags.join(' · '))}</span>` : ''}
      <p>${esc(T(t.how))}</p>
      ${count ? `<p class="count">${esc(count)}</p>` : ''}
      ${t.have ? `<p><span class="sign ok">${esc(T('Done, according to the save'))}</span></p>` : ''}
      ${riskAccepted && t.can && !hasTrophy(t) ? markButton(t.id, T('Get this trophy')) : ''}</div></li>`;
}

function panelTrophies() {
  const { list, beacon } = state.model.trophies, [n, of] = trophyCount();
  const groups = GROUPS.map(([id, title, text]) => {
    const all = list.filter(t => t.group === id), show = hideDone ? all.filter(t => !hasTrophy(t)) : all;
    return `<details class="trophies" data-group="${id}" ${openGroups.has(id) ? 'open' : ''}>
      <summary>${esc(T(title))} <small>${esc(T('{0} of {1}', all.filter(hasTrophy).length, all.length))}</small></summary>
      ${text ? `<p class="label">${esc(T(text))}</p>` : ''}
      ${id === 'boss' && riskAccepted && state.model.trophies.bosses ? markButton('bosses', T('Get the bosses’ trophies, Fallen and Utmost Insight, all together')) : ''}
      ${show.length ? `<ul>${show.map(trophyRow).join('')}</ul>` : `<p>${esc(T('You have them all.'))}</p>`}</details>`;
  }).join('');
  return `
    <div class="panel-head"><h2>${esc(T('Trophies'))}</h2><span>${esc(T('{0} of {1}, plus the platinum', n, of))}</span></div>
    <p class="panel-intro">${esc(T('A guide to the platinum. It gives away bosses and endings, and changes nothing unless you ask for a trophy.'))}</p>
    ${beacon === null ? '' : `<div class="note"><strong>${esc(beacon ? T('You have cleansed a beacon') : T('Before you touch a beacon'))}</strong><p>${esc(beacon
    ? T('In this playthrough only the Radiant ending is left. The Adyr and Umbral endings, and the quests of Damarose and the Iron Wayfarer, have to wait for the next one.')
    : T('You haven’t cleansed any, so the three endings are still open. Cleansing just one closes the Adyr and Umbral endings for this playthrough.'))}</p></div>`}
    <div class="note" style="border-style:solid;border-color:var(--warn)"><strong>${esc(T('Getting trophies with Savesmith: read this first'))}</strong>
      <p>${esc(T('Savesmith can mark what a trophy asks for as done, and the game gives it when it loads the save. Before you do it:'))}</p>
      <ul style="display:block;list-style:disc;padding-left:20px">${RISKS.map(r => `<li style="display:list-item">${esc(T(r))}</li>`).join('')}</ul>
      <p class="hide-done"><input type="checkbox" id="risk" ${riskAccepted ? 'checked' : ''}><label for="risk">${esc(T('I understand the risks and take them on myself'))}</label></p></div>
    <p class="hide-done"><input type="checkbox" id="hide-done" ${hideDone ? 'checked' : ''}><label for="hide-done">${esc(T('Hide the ones I have'))}</label></p>
    ${groups}
    <div class="note"><strong>${esc(T('Where this comes from'))}</strong><p>${esc(T('The save doesn’t keep your trophies, only part of what they ask for. Tick by hand the ones it doesn’t show: this browser remembers them.'))}</p>
      <p>${T('Requirements after {0}. Its totals are from October 2023, and later updates added items.', '<a href="https://www.powerpyx.com/lords-of-the-fallen-2023-trophy-guide-roadmap/" target="_blank" rel="noopener noreferrer">PowerPyx</a>')}</p></div>`;
}

const saveLabel = s => (s.ok ? T('{0}, level {1}', s.name, s.level) : s.name);
const VIEWS = { saves: viewSaves, editor: viewEditor };
function langChanged() {}

/* ---------- events */
document.addEventListener('toggle', e => {
  const g = e.target.dataset?.group;
  if (g) openGroups[e.target.open ? 'add' : 'delete'](g);
}, true);
document.addEventListener('input', e => {
  if (e.target.id !== 'find-q') return;
  find.q = e.target.value;
  draw();
});
document.addEventListener('change', e => {
  if (e.target.id === 'find-c') { find.cat = e.target.value; return draw(); }
  const id = e.target.dataset.tick;
  if (e.target.id === 'risk') {
    riskAccepted = e.target.checked;
    if (!riskAccepted) state.changes.trophies = [];
    draw();
    return document.getElementById('risk')?.focus({ preventScroll: true });
  }
  if (e.target.dataset.attr) {
    const n = parseNumber(e.target.value);
    if (Number.isFinite(n)) setAttr(e.target.dataset.attr, n);
    return draw();
  }
  if (id || e.target.id === 'hide-done') {
    if (id) {
      ticked[e.target.checked ? 'add' : 'delete'](id);
      try { localStorage.setItem(TICKS, JSON.stringify([...ticked])); } catch { /* storage off: kept for this visit */ }
    } else hideDone = e.target.checked;
    const focus = e.target.id;
    draw();
    return document.getElementById(focus)?.focus({ preventScroll: true });
  }
  if (e.target.id !== 'v-in') return;
  const v = parseNumber(e.target.value);
  if (Number.isFinite(v)) setVigor(v);
  draw();
});
document.addEventListener('click', e => {
  const d = e.target.closest('button')?.dataset || {}, n = d.vigor, gear = state.model?.gear || [], c = state.changes;
  if (d.gear) { setGear([d.gear], !c.gear.includes(d.gear)); return draw(); }
  if (d.cat) {
    const ids = gear.filter(g => g.category === d.cat && !g.held).map(g => g.id);
    setGear(ids, !ids.every(id => c.gear.includes(id)));
    return draw();
  }
  if (d.mark && riskAccepted) {
    c.trophies = c.trophies.includes(d.mark) ? c.trophies.filter(x => x !== d.mark) : [...c.trophies, d.mark];
    return draw();
  }
  if (d.act === 'build') { c.build = !c.build; c.attributes = {}; return draw(); }
  if (d.act === 'max-attrs') { ATTRS.forEach(([k]) => setAttr(k, state.model.attributeMax)); return draw(); }
  if (d.act === 'fragments') { c.fragments = state.model.fragmentMax; return draw(); }
  if (d.act === 'no-fragments') { c.fragments = null; return draw(); }
  if (d.act === 'all-gear') { setGear(gear.filter(g => !g.held).map(g => g.id), true); return draw(); }
  if (d.act === 'no-gear') { c.gear = []; return draw(); }
  if (d.act === 'upgraded') { c.upgraded = !c.upgraded; return draw(); }
  if (n) { setVigor((state.changes.vigor ?? state.model.vigor) + +n); draw(); }
});

start();
