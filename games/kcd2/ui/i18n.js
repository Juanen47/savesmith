'use strict';
/* Forja translations. The page is written in English; T(text, ...args) gives the chosen language's text.
   Each language other than English has i18n/<code>.json: {"English text": "translation"}, where {0}, {1}, ... stand for
   the parts that change (numbers, names). A text the server built (task messages) is matched against those templates.
   Names that come from the save or the console (places, PSN names, item names) are never translated. */
const I18N = (() => {
  const LANGS = [['en', 'English'], ['es', 'Español']];
  const KEY = 'forja-language';
  const LOCALE = { en: 'en-GB', es: 'es-ES' };
  let lang = 'en', dict = {}, templates = [];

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
      const saved = localStorage.getItem(KEY);
      if (LANGS.some(([c]) => c === saved)) return saved;
    } catch { /* storage off: use the browser's language */ }
    return (navigator.language || '').toLowerCase().startsWith('es') ? 'es' : 'en';
  }

  async function use(code) {
    let d = {};
    if (code !== 'en') {
      try { d = await fetch(`i18n/${code}.json`).then(r => (r.ok ? r.json() : {})); } catch { d = {}; }
    }
    lang = code; dict = d;
    templates = Object.entries(d).filter(([k]) => /\{\d+\}/.test(k)).map(([k, v]) =>
      [new RegExp('^' + k.split(/(\{\d+\})/).map(p => (/^\{\d+\}$/.test(p) ? '(.+?)' : quote(p))).join('') + '$'), v]);
    document.documentElement.lang = code;
    // the page's fixed texts: an element's English text (or attribute) is kept in data-i18n / data-i18n-<attr>
    document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = T(el.dataset.i18n); });
    document.querySelectorAll('[data-i18n-aria]').forEach(el => el.setAttribute('aria-label', T(el.dataset.i18nAria)));
    document.title = T('Forja · KCD2 save editor');
  }

  async function set(code) {
    try { localStorage.setItem(KEY, code); } catch { /* not kept: still switches for this visit */ }
    await use(code);
  }

  return { T, use, set, chosen, LANGS, get lang() { return lang; }, get locale() { return LOCALE[lang]; } };
})();
const T = I18N.T;
