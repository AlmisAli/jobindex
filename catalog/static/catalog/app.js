'use strict';
(() => {
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const toast = (message, type = 'success') => {
    const region = $('#toast-region');
    if (!region) return;
    const item = document.createElement('div');
    item.className = `toast toast-${type}`;
    if (type === 'error') item.setAttribute('role', 'alert');
    const text = document.createElement('span');
    text.textContent = message;
    const close = document.createElement('button');
    close.type = 'button'; close.className = 'icon-button'; close.textContent = '×';
    close.setAttribute('aria-label', 'Dismiss notification');
    close.addEventListener('click', () => item.remove());
    item.append(text, close); region.append(item);
    while (region.children.length > 3) region.firstElementChild.remove();
    if (type !== 'error') setTimeout(() => item.remove(), 6500);
  };
  window.jobindexToast = toast;
  const closeMenu = menu => { menu.open = false; };
  document.addEventListener('click', event => {
    const appearance = event.target.closest('[data-theme-option]');
    if (appearance) {
      window.jobindexAppearance(appearance.dataset.themeOption);
      const menu = appearance.closest('details'); closeMenu(menu); $('summary', menu).focus();
    }
    $$('[data-menu][open]').forEach(menu => { if (!menu.contains(event.target)) closeMenu(menu); });
    const close = event.target.closest('[data-close-dialog]');
    if (close) close.closest('dialog').close();
  });
  document.addEventListener('keydown', event => {
    const menu = event.target.closest('[data-menu]');
    if (!menu) return;
    if (event.key === 'Escape') { closeMenu(menu); $('summary', menu).focus(); event.preventDefault(); return; }
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault(); menu.open = true;
    const items = $$('[role^="menuitem"]', menu);
    const current = items.indexOf(document.activeElement);
    const index = event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1 :
      (current + (event.key === 'ArrowUp' ? -1 : 1) + items.length) % items.length;
    items[index]?.focus();
  });
  const actionMessage = status => status === 403 ? 'Your session may have expired. Refresh the page and try again.' :
    status === 429 ? 'Too many requests. Please wait a moment before trying again.' :
    status === 404 ? 'This job is no longer available.' : 'That change could not be saved. Please try again.';
  const unavailable = (panel, message, retry, label = 'Try again') => {
    panel.replaceChildren();
    const box = document.createElement('div'); box.className = 'empty-state'; box.setAttribute('role', 'alert');
    const heading = document.createElement('h2'); heading.textContent = 'Let’s try that again';
    const text = document.createElement('p'); text.textContent = message;
    const button = document.createElement('button'); button.type = 'button'; button.className = 'btn btn-secondary';
    button.textContent = label; button.addEventListener('click', retry);
    box.append(heading, text, button); panel.append(box);
  };
  const refreshResults = () => {
    const searchForm = $('[data-search-form]');
    const url = new URL(searchForm ? location.href : $('.back-link')?.href || '/', location.href);
    if (searchForm) url.pathname = new URL(searchForm.action).pathname;
    url.searchParams.delete('job'); location.assign(url);
  };
  const withdrawJob = (jobId, panel) => {
    $$('[data-job-card]').filter(card => card.dataset.jobCard === jobId).forEach(card => card.remove());
    const remaining = $$('[data-job-card]').length;
    const heading = $('#results-title'); if (heading) heading.textContent = 'Your results';
    const summary = $('.results-header > div > .muted');
    if (summary) summary.textContent = `${remaining} shown · Availability changed.`;
    const list = $('.result-list');
    if (list && !remaining) {
      const note = document.createElement('p'); note.className = 'empty-help';
      note.textContent = 'No jobs remain on this page. Search again for current availability.'; list.replaceChildren(note);
    }
    const article = $$('[data-detail-job]').find(item => item.dataset.detailJob === jobId);
    if (panel || article) {
      if (!$('[data-search-form]')) document.title = 'Job unavailable · JobIndexer';
      unavailable(panel || article.parentElement, 'This job is no longer available. Refresh your search for current opportunities.', refreshResults, 'Refresh results');
      $$('[data-job-card].is-selected').forEach(card => {
        card.classList.remove('is-selected'); $$('[aria-current]', card).forEach(link => link.removeAttribute('aria-current'));
      });
    }
  };
  const savingJobs = new Set();
  document.addEventListener('submit', async event => {
    const form = event.target.closest('form[data-save-job], form[data-save-search]');
    if (!form) return;
    event.preventDefault();
    const jobId = form.dataset.jobId;
    if (!form.reportValidity() || form.dataset.pending === 'true' || (jobId && savingJobs.has(jobId))) return;
    form.dataset.pending = 'true';
    if (jobId) savingJobs.add(jobId);
    const affected = jobId ? $$('form[data-save-job]').filter(other => other.dataset.jobId === jobId) : [form];
    const buttons = affected.flatMap(other => $$('button[type="submit"]', other));
    buttons.forEach(button => { button.disabled = true; });
    const errorBox = $('[data-form-error]', form); if (errorBox) errorBox.hidden = true;
    try {
      const response = await fetch(form.action, {method: 'POST', body: new FormData(form), credentials: 'same-origin',
        cache: 'no-store', headers: {'X-Jobindex-Action': '1', 'Accept': 'application/json'}});
      if (response.redirected && new URL(response.url).pathname.startsWith('/accounts/login/')) {
        location.assign(response.url); return;
      }
      let data;
      try { data = await response.json(); } catch (_) { throw new Error(actionMessage(response.status)); }
      if (response.status === 404 && form.matches('[data-save-job]') && form.dataset.saved !== 'true') withdrawJob(jobId);
      if (!response.ok || data.ok === false) throw new Error(data.message || actionMessage(response.status));
      if (form.matches('[data-save-job]')) {
        const jobId = form.dataset.jobId;
        $$('form[data-save-job]').filter(other => other.dataset.jobId === jobId).forEach(other => {
          other.action = data.action_url;
          other.dataset.saved = String(data.saved);
          const button = $('button', other);
          button.classList.toggle('is-saved', data.saved);
          button.setAttribute('aria-pressed', String(data.saved));
          button.setAttribute('aria-label', data.saved ? 'Remove saved job' : 'Save job');
          button.title = data.saved ? 'Remove saved job' : 'Save job';
          const label = $('[data-save-label]', other); if (label) label.textContent = data.saved ? 'Saved' : 'Save job';
        });
      } else form.closest('dialog')?.close();
      toast(data.message || 'Saved.');
    } catch (error) {
      const message = error instanceof TypeError ? 'Connection lost. Your change was not confirmed. Please try again.' : error.message;
      if (errorBox) { errorBox.textContent = message; errorBox.hidden = false; }
      toast(message, 'error');
    } finally {
      delete form.dataset.pending;
      if (jobId) savingJobs.delete(jobId);
      buttons.forEach(button => { button.disabled = false; });
    }
  });

  const form = $('[data-search-form]');
  if (!form) return;
  const workspace = $('#workspace');
  const layout = $('[data-search-layout]');
  const inlineError = $('#search-inline-error');
  const announcement = $('#search-announcement');
  const locationInput = $('#location');
  const suggestions = $('#location-suggestions');
  const filterPanel = $('#filters-panel');
  const filterDialog = $('#filter-dialog');
  const mobile = matchMedia('(max-width: 760px)');
  const drawer = matchMedia('(max-width: 1100px)');
  const fields = ['q', 'location', 'work_model', 'seniority', 'min_salary', 'max_salary', 'currency', 'period', 'basis', 'sort'];
  let searchController, detailController, suggestController, searchTimer, suggestTimer;
  let searchSequence = 0, detailSequence = 0, composing = false, retryAfter = 0;
  let suggestionIndex = -1, filterOpener, selectedOpener;
  const showError = message => { inlineError.textContent = message; inlineError.hidden = false; };
  const hideError = () => { inlineError.hidden = true; inlineError.textContent = ''; };
  const parseHTML = html => new DOMParser().parseFromString(html, 'text/html');
  // HTMX owns HTML transport only. This controller retains cancellation, history,
  // focus and permission-withdrawal handling; no hx-* listener duplicates it.
  const fragmentRequest = (url, signal, fragment) => new Promise((resolve, reject) => {
    if (!window.htmx) {
      location.assign(url);
      reject(new DOMException('Native navigation', 'AbortError'));
      return;
    }
    const source = document.createElement('span');
    source.hidden = true;
    document.body.append(source);
    const abort = () => window.htmx.trigger(source, 'htmx:abort');
    signal.addEventListener('abort', abort, {once: true});
    const cleanup = () => { signal.removeEventListener('abort', abort); source.remove(); };
    window.htmx.ajax('GET', url.href, {
      source, target: source, swap: 'none',
      headers: {'X-Jobindex-Fragment': fragment, 'Cache-Control': 'no-cache'},
      handler: (_, info) => {
        const xhr = info.xhr;
        resolve({
          ok: xhr.status >= 200 && xhr.status < 300,
          status: xhr.status,
          headers: {get: name => xhr.getResponseHeader(name)},
          text: async () => xhr.responseText,
        });
      },
    }).catch(() => reject(signal.aborted ? new DOMException('Cancelled', 'AbortError') : new TypeError('Connection lost')))
      .finally(cleanup);
    if (signal.aborted) abort();
  });
  const controls = name => [...form.elements].filter(control => control.name === name);
  const setField = (name, value) => controls(name).forEach(control => {
    if (control.type === 'radio') control.checked = control.value === value;
    else control.value = value;
  });
  const updateFilterCount = () => {
    const values = new FormData(form);
    const count = fields.filter(name => !['q', 'sort'].includes(name) && values.get(name) &&
      !(name === 'basis' && values.get(name) === 'explicit')).length;
    $$('[data-filter-count]').forEach(badge => { badge.textContent = String(count); badge.hidden = count === 0; });
  };
  const salaryValidity = () => {
    const values = new FormData(form);
    const amounts = values.get('min_salary') || values.get('max_salary');
    controls('currency').forEach(control => { control.required = Boolean(amounts); });
    controls('period').forEach(control => { control.required = Boolean(amounts); });
    const low = values.get('min_salary'), high = values.get('max_salary');
    const maximum = controls('max_salary')[0];
    if (maximum) maximum.setCustomValidity(low && high && Number(low) > Number(high) ? 'Maximum pay must be at least the minimum.' : '');
    return form.checkValidity();
  };
  const reportSearchValidity = () => {
    const invalid = [...form.elements].find(control => control.willValidate && !control.validity.valid);
    if (invalid && filterPanel.contains(invalid)) {
      for (let node = invalid.parentElement; node && node !== filterPanel; node = node.parentElement) {
        if (node.tagName === 'DETAILS') node.open = true;
      }
      if (drawer.matches && !filterDialog.open) {
        filterOpener = $('[data-open-filters]'); filterDialog.append(filterPanel); filterDialog.showModal();
      } else if (!drawer.matches) {
        layout.dataset.filters = 'open'; $('[data-open-filters]').setAttribute('aria-expanded', 'true');
      }
    }
    form.reportValidity();
  };
  const formURL = () => {
    const url = new URL(form.action);
    for (const [key, value] of new FormData(form)) {
      if (!fields.includes(key) || !String(value).trim() || (key === 'basis' && value === 'explicit') ||
          (key === 'sort' && value === 'recommended')) continue;
      url.searchParams.set(key, String(value).trim());
    }
    return url;
  };
  const syncForm = url => {
    fields.forEach(name => setField(name, url.searchParams.get(name) || (name === 'basis' ? 'explicit' : name === 'sort' ? 'recommended' : '')));
    salaryValidity(); updateFilterCount();
  };
  const historyState = () => ({resultScroll: $('.results-panel', workspace)?.scrollTop || 0, pageScroll: scrollY});
  const rememberPosition = () => history.replaceState({...history.state, ...historyState()}, '', location.href);
  const writeURL = (url, replace = false) => {
    if (replace) history.replaceState({}, '', url);
    else if (url.href !== location.href) history.pushState({}, '', url);
  };
  const closeSuggestions = () => {
    suggestions.hidden = true; locationInput.setAttribute('aria-expanded', 'false');
    locationInput.removeAttribute('aria-activedescendant'); suggestionIndex = -1;
  };
  const setBusy = busy => { workspace.setAttribute('aria-busy', String(busy)); };
  const search = async (inputURL, {pop = false, restore = null, push = true} = {}) => {
    const url = new URL(inputURL, location.href);
    if (url.origin !== location.origin || url.pathname !== new URL(form.action).pathname) return;
    if (Date.now() < retryAfter) { showError('Please wait before updating your search again.'); return; }
    const sequence = ++searchSequence; ++detailSequence;
    searchController?.abort(); detailController?.abort();
    if (pop) { suggestController?.abort(); closeSuggestions(); }
    searchController = new AbortController();
    if (!pop) rememberPosition();
    setBusy(true); hideError(); announcement.textContent = 'Updating results.';
    try {
      const response = await fragmentRequest(url, searchController.signal, 'search');
      if (sequence !== searchSequence) return;
      if (!response.ok) {
        if (response.status === 429) retryAfter = Date.now() + (Number(response.headers.get('Retry-After')) || 60) * 1000;
        const message = response.status === 400 ? 'Check your search and pay filters, or start with a fresh page.' :
          response.status === 429 ? 'Search is updating too quickly. Please wait a moment and try again.' :
          'Results are temporarily unavailable. Your search has been kept.';
        if (response.status !== 400 && response.status !== 429) unavailable(workspace, message, () => search(url, {pop, push}));
        throw new Error(message);
      }
      const page = parseHTML(await response.text());
      if (sequence !== searchSequence) return;
      const results = $('.results-panel', page), detail = $('.detail-panel', page);
      if (!results || !detail) throw new Error('The results could not be displayed. Please refresh the page.');
      workspace.replaceChildren(results, detail);
      syncForm(url);
      layout.dataset.mobileDetail = String(Boolean(url.searchParams.get('job') && $('[data-detail-job]', workspace)));
      if (!pop && push) writeURL(url);
      if (restore) {
        results.scrollTop = restore.resultScroll || 0;
        window.scrollTo({top: restore.pageScroll || 0, behavior: 'instant'});
      }
      const count = $('[data-result-count]', workspace)?.textContent;
      announcement.textContent = count !== undefined ? `${count} matching jobs. Results updated.` : 'Results updated.';
    } catch (error) {
      if (error.name === 'AbortError' || sequence !== searchSequence) return;
      const message = error instanceof TypeError ? 'Connection lost. Check your connection and try searching again.' : error.message;
      showError(message); announcement.textContent = 'Search was not updated.';
    } finally { if (sequence === searchSequence) setBusy(false); }
  };
  const detail = async link => {
    const url = new URL(link.href, location.href);
    if (url.origin !== location.origin) return;
    const sequence = ++detailSequence;
    detailController?.abort(); detailController = new AbortController();
    const panel = $('[data-detail-panel]', workspace); if (!panel) return;
    selectedOpener = link; rememberPosition();
    panel.setAttribute('aria-busy', 'true');
    layout.dataset.mobileDetail = 'true';
    if (mobile.matches) panel.scrollIntoView({block: 'start', behavior: 'instant'});
    try {
      const response = await fragmentRequest(url, detailController.signal, 'detail');
      if (sequence !== detailSequence) return;
      if (!response.ok) {
        const failure = new Error(response.status === 404 ? 'This job is no longer available. Try another role.' : 'This job is temporarily unavailable. Please try again.');
        failure.status = response.status; throw failure;
      }
      const page = parseHTML(await response.text());
      if (sequence !== detailSequence) return;
      const article = $('[data-detail-job]', page);
      if (!article) throw new Error('The job details could not be displayed.');
      panel.replaceChildren(article); panel.scrollTop = 0;
      const jobId = article.dataset.detailJob;
      $$('[data-job-card]', workspace).forEach(card => {
        const selected = card.dataset.jobCard === jobId; card.classList.toggle('is-selected', selected);
        $$('[data-job-link]', card).forEach(anchor => { if (selected) anchor.setAttribute('aria-current', 'true'); else anchor.removeAttribute('aria-current'); });
      });
      const address = new URL(location.href); address.searchParams.set('job', jobId); writeURL(address);
      $('[data-detail-title]', panel)?.focus({preventScroll: true});
    } catch (error) {
      if (error.name === 'AbortError' || sequence !== detailSequence) return;
      if (error.status === 404) withdrawJob(link.dataset.jobLink, panel);
      else unavailable(panel, error instanceof TypeError ? 'Connection lost. Please try again.' : error.message, () => detail(link));
      const back = document.createElement('button'); back.type = 'button'; back.className = 'btn btn-ghost mobile-only';
      back.dataset.detailBack = ''; back.textContent = 'Back to results'; panel.prepend(back);
    } finally { if (sequence === detailSequence) panel.removeAttribute('aria-busy'); }
  };
  const submitSearch = explicit => {
    if (composing || (!explicit && filterDialog.open)) return;
    clearTimeout(searchTimer);
    if (!salaryValidity()) {
      if (explicit) reportSearchValidity();
      return;
    }
    if (explicit) closeSuggestions();
    if (filterDialog.open) filterDialog.close();
    search(formURL());
  };
  form.noValidate = true;
  form.addEventListener('submit', event => { event.preventDefault(); submitSearch(true); });
  document.addEventListener('compositionstart', event => { if (event.target.form === form) composing = true; });
  document.addEventListener('compositionend', event => { if (event.target.form === form) { composing = false; submitSearch(false); } });
  document.addEventListener('input', event => {
    if (event.target.form !== form) return;
    if (event.target.name === 'currency') event.target.value = event.target.value.toUpperCase();
    updateFilterCount(); salaryValidity();
    if (event.isComposing || composing) return;
    clearTimeout(searchTimer);
    if (!filterDialog.open) searchTimer = setTimeout(() => submitSearch(false), 350);
  });
  document.addEventListener('change', event => {
    if (event.target.form === form && ['select-one', 'radio'].includes(event.target.type)) {
      updateFilterCount(); if (!filterDialog.open) submitSearch(false);
    }
  });
  const moveFiltersHome = () => {
    if (filterPanel.parentElement === filterDialog) layout.insertBefore(filterPanel, workspace);
    filterOpener?.focus({preventScroll: true});
  };
  filterDialog.addEventListener('close', moveFiltersHome);
  const syncFilterToggle = () => {
    const button = $('[data-open-filters]');
    button.setAttribute('aria-controls', drawer.matches ? 'filter-dialog' : 'filters-panel');
    if (drawer.matches) { button.setAttribute('aria-haspopup', 'dialog'); button.removeAttribute('aria-expanded'); }
    else { button.removeAttribute('aria-haspopup'); button.setAttribute('aria-expanded', String(layout.dataset.filters !== 'closed')); }
  };
  drawer.addEventListener('change', () => { if (!drawer.matches && filterDialog.open) filterDialog.close(); syncFilterToggle(); });
  syncFilterToggle();
  document.addEventListener('click', event => {
    const filterOpen = event.target.closest('[data-open-filters]');
    if (filterOpen) {
      if (drawer.matches) { filterOpener = filterOpen; filterDialog.append(filterPanel); filterDialog.showModal(); }
      else { const closed = layout.dataset.filters !== 'closed'; layout.dataset.filters = closed ? 'closed' : 'open'; filterOpen.setAttribute('aria-expanded', String(!closed)); }
    }
    if (event.target.closest('[data-close-filters]')) filterDialog.close();
    const back = event.target.closest('[data-detail-back]');
    if (back) {
      layout.dataset.mobileDetail = 'false'; const url = new URL(location.href); url.searchParams.delete('job'); writeURL(url);
      if (selectedOpener?.isConnected) { selectedOpener.focus({preventScroll: true}); selectedOpener.scrollIntoView({block: 'nearest'}); }
    }
    const anchor = event.target.closest('a[data-search-link], a[data-clear-filters]');
    if (anchor && !event.ctrlKey && !event.metaKey && !event.shiftKey && event.button === 0) { event.preventDefault(); clearTimeout(searchTimer); search(anchor.href); return; }
    const jobLink = event.target.closest('a[data-job-link]');
    if (jobLink && !event.ctrlKey && !event.metaKey && !event.shiftKey && event.button === 0) { event.preventDefault(); detail(jobLink); return; }
    const openSave = event.target.closest('[data-open-save-search]');
    if (openSave) {
      if (!salaryValidity()) { reportSearchValidity(); return; }
      const dialog = $('#save-search-dialog'); if (!dialog) return;
      const state = $('[data-search-state]', dialog); state.replaceChildren();
      const values = new FormData(form);
      fields.forEach(name => { const input = document.createElement('input'); input.type = 'hidden'; input.name = name; input.value = values.get(name) || ''; state.append(input); });
      dialog.showModal(); $('#search-name', dialog).focus();
    }
  });
  window.addEventListener('popstate', event => { clearTimeout(searchTimer); syncForm(new URL(location.href)); search(location.href, {pop: true, restore: event.state}); });
  window.addEventListener('pageshow', event => { if (event.persisted) search(location.href, {pop: true, restore: history.state}); });
  const chooseSuggestion = item => {
    locationInput.value = item.textContent; closeSuggestions(); locationInput.focus(); submitSearch(false);
  };
  locationInput.addEventListener('input', () => {
    clearTimeout(suggestTimer); suggestController?.abort(); closeSuggestions();
    const value = locationInput.value.trim(); if (value.length < 2 || composing) return;
    suggestTimer = setTimeout(async () => {
      suggestController = new AbortController();
      const url = new URL(form.dataset.locationsUrl, location.href); url.searchParams.set('q', value);
      try {
        const response = await fetch(url, {signal: suggestController.signal, cache: 'no-store', credentials: 'same-origin'});
        if (!response.ok) return;
        const data = await response.json();
        if (locationInput.value.trim() !== value || document.activeElement !== locationInput) return;
        suggestions.replaceChildren();
        (Array.isArray(data.suggestions) ? data.suggestions.slice(0, 8) : []).forEach((text, index) => {
          if (typeof text !== 'string') return;
          const item = document.createElement('li'); item.id = `location-option-${index}`; item.setAttribute('role', 'option');
          item.setAttribute('aria-selected', 'false'); item.textContent = text;
          item.addEventListener('mousedown', event => { event.preventDefault(); chooseSuggestion(item); });
          suggestions.append(item);
        });
        suggestions.hidden = !suggestions.children.length; locationInput.setAttribute('aria-expanded', String(!suggestions.hidden));
      } catch (_) { /* Free-text location search remains available. */ }
    }, 220);
  });
  locationInput.addEventListener('keydown', event => {
    if (event.key === 'Escape') { closeSuggestions(); return; }
    if (suggestions.hidden) return;
    const items = [...suggestions.children];
    if (['ArrowDown', 'ArrowUp'].includes(event.key)) {
      event.preventDefault(); suggestionIndex = (suggestionIndex + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
      items.forEach((item, index) => item.setAttribute('aria-selected', String(index === suggestionIndex)));
      locationInput.setAttribute('aria-activedescendant', items[suggestionIndex].id);
    } else if (event.key === 'Enter' && suggestionIndex >= 0) { event.preventDefault(); chooseSuggestion(items[suggestionIndex]); }
  });
  locationInput.addEventListener('blur', () => { closeSuggestions(); });
  document.addEventListener('click', event => { if (!event.target.closest('.search-location')) closeSuggestions(); });
  salaryValidity(); updateFilterCount();
})();
