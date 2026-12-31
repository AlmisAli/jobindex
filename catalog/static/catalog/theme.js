(() => {
  const root = document.documentElement;
  root.classList.add('js');
  let preference = 'system';
  try { preference = localStorage.getItem('jobindex.appearance') || 'system'; } catch (_) { /* Storage is optional. */ }
  if (!['light', 'dark', 'system'].includes(preference)) preference = 'system';
  const media = matchMedia('(prefers-color-scheme: dark)');
  const apply = () => {
    root.dataset.theme = preference === 'system' ? (media.matches ? 'dark' : 'light') : preference;
    root.dataset.appearance = preference;
    document.querySelectorAll('[data-theme-option]').forEach(button => {
      button.setAttribute('aria-checked', String(button.dataset.themeOption === preference));
    });
  };
  window.jobindexAppearance = value => {
    if (!['light', 'dark', 'system'].includes(value)) return;
    preference = value;
    try { localStorage.setItem('jobindex.appearance', value); } catch (_) { /* Keep the session preference. */ }
    apply();
  };
  media.addEventListener('change', apply);
  document.addEventListener('DOMContentLoaded', apply);
  window.addEventListener('storage', event => {
    if (event.key === 'jobindex.appearance') {
      preference = ['light', 'dark', 'system'].includes(event.newValue) ? event.newValue : 'system';
      apply();
    }
  });
  apply();
})();
