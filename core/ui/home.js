'use strict';
/* The page to choose a game: only its language needs a script. */
(async () => {
  const sel = document.querySelector('#lang'), code = I18N.chosen();
  sel.innerHTML = I18N.LANGS.map(([c, name]) => `<option value="${c}" lang="${c}"${c === code ? ' selected' : ''}>${name}</option>`).join('');
  sel.addEventListener('change', () => I18N.set(sel.value));
  await I18N.use(code);
})();
