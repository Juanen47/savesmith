'use strict';
/* Savesmith translations. The page is written in English; T(text, ...args) gives the chosen language's text.
   Each language other than English has i18n/<code>.json, one in core/ui for what every game shares and one in each game's
   ui: {"English text": "translation"}, where {0}, {1}, ... stand for the parts that change (numbers, names). A text the server built (task messages) is matched against those templates.
   Item names have their own file, i18n/items.<code>.json ({"English name": "name"}), read by I18N.item(name): they are
   Savesmith's translations, not the game's own. Other names from the save or the console (places, PSN names) stay as they are. */
const I18N = (() => {
  const LANGS = [['en', 'English'], ['es', 'Español']];
  const KEY = 'savesmith-language', OLD_KEY = 'forja-language';   // Forja: the name up to 0.1.0
  const LOCALE = { en: 'en-GB', es: 'es-ES' };
  const TITLE = document.title;
  let lang = 'en', dict = {}, items = {}, templates = [];

  const fill = (s, args) => s.replace(/\{(\d+)\}/g, (m, i) => (args[i] !== undefined ? args[i] : m));
  const quote = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

  function T(text, ...args) {
    const s = dict[text];
    if (s !== undefined) return fill(s, args);
    if (!args.length && text) {                 // a server text: one of the templates, with its parts filled in
      for (const [re, tr] of templates) {
        const m = re.exec(text);
        if (m) return fill(tr, m.slice(1));
      }
    }
    return fill(String(text ?? ''), args);
  }

  function chosen() {
    try {
      const saved = localStorage.getItem(KEY) || localStorage.getItem(OLD_KEY);
      if (LANGS.some(([c]) => c === saved)) return saved;
    } catch { /* storage off: use the browser's language */ }
    return (navigator.language || '').toLowerCase().startsWith('es') ? 'es' : 'en';
  }

  async function use(code) {
    let d = {}, it = {};
    if (code !== 'en') {
      const get = f => fetch(f).then(r => (r.ok ? r.json() : {})).catch(() => ({}));
      const game = document.body.dataset.id;
      const [shared, own, names] = await Promise.all([get(`/i18n/${code}.json`), game ? get(`i18n/${code}.json`) : {}, game ? get(`i18n/items.${code}.json`) : {}]);
      d = { ...shared, ...own }; it = names;
    }
    lang = code; dict = d; items = it;
    templates = Object.entries(d).filter(([k]) => /\{\d+\}/.test(k)).map(([k, v]) =>
      [new RegExp('^' + k.split(/(\{\d+\})/).map(p => (/^\{\d+\}$/.test(p) ? '(.+?)' : quote(p))).join('') + '$'), v]);
    document.documentElement.lang = code;
    // the page's fixed texts: an element's English text (or attribute) is kept in data-i18n / data-i18n-<attr>
    document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = T(el.dataset.i18n); });
    document.querySelectorAll('[data-i18n-aria]').forEach(el => el.setAttribute('aria-label', T(el.dataset.i18nAria)));
    document.title = T(TITLE);
  }

  async function set(code) {
    try { localStorage.setItem(KEY, code); } catch { /* not kept: still switches for this visit */ }
    await use(code);
  }

  const item = name => items[name] || name;

  return { T, item, use, set, chosen, LANGS, get lang() { return lang; }, get locale() { return LOCALE[lang]; } };
})();
const T = I18N.T;
