'use strict';
/* The KCD2 editor. core/ui/shared.js, loaded before it, has the connection to the PS5, the downloads and the frame of the
   page. Written in English; T() (i18n.js) gives each text in the chosen language. */

const fmtG = n => fmtN(n, 1);
const MAX = 30;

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

const saveLabel = s => `${T(s.type)} ${s.id ?? ''} · ${s.region} · ${s.when}`;
const VIEWS = { saves: viewSaves, editor: viewEditor };
function langChanged() { if (state.catalog.q.trim().length > 1 || state.catalog.cat) runCatalog(); }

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

document.addEventListener('change', e => {
  if (e.target.id === 'cat-c') { state.catalog.cat = e.target.value; runCatalog(); }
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
  if (d.g) { state.changes.groschen = Math.round(((state.changes.groschen ?? state.model.groschen) + +d.g) * 10) / 10; return draw(); }
  if (d.gset) { state.changes.groschen = +d.gset; return draw(); }
  if (d.lvl) { const [k, n, step] = d.lvl.split(':'); const ch = k === 'skill' ? state.changes.skills : state.changes.attributes; const base = (k === 'skill' ? state.model.skills : state.model.attributes).find(s => s.name === n); setLevel(k, n, (ch[n] ?? base.level) + +step); return draw(); }
  if (d.trophy) { toggleTrophy(d.trophy); return draw(); }
  if (d.recipes) { const l = state.changes.recipes, i = l.indexOf(d.recipes); if (i < 0) l.push(d.recipes); else l.splice(i, 1); return draw(); }
  if (d.pp) { const [kind, n, step] = d.pp.split(':'); setPP(n, pp(n, false, kind) + +step, kind); return draw(); }
  if (d.lvlset) { const [k, n, v] = d.lvlset.split(':'); setLevel(k, n, +v); return draw(); }
  if (d.info) return toggleInfo(d.info);
  if (d.add) { state.changes.addItems.push({ cls: d.add, name: d.name, amount: 1 }); return draw(); }
  if (d.remove !== undefined) { state.changes.addItems.splice(+d.remove, 1); return draw(); }
  switch (d.act) {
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
  }
});

start();
