/* EventFlow — server adapter.
   When the page is served by the Django backend, Store reads events and tickets from /api/ and buys through it.
   Opened as plain files or from another static server, the API is missing and the local demo Store stays as is.
   Reads stay synchronous (from a cache filled before the first render); buy and addEvent become async. */
(function () {
  const { Store, CATS } = window.EF;
  const { esc, toast, openModal } = window.UI;

  const state = { user: null, events: [], tickets: [] };
  Store.remote = false;

  class ApiError extends Error {
    constructor(status, data) {
      super(errorText(data, status));
      this.status = status;
      this.data = data || {};
    }
  }

  /* The first readable message in a DRF error body. */
  function errorText(data, status) {
    if (data == null) return status === 0 ? 'Нет связи с сервером' : `Ошибка сервера (${status})`;
    if (typeof data === 'string') return data;
    if (Array.isArray(data)) return errorText(data[0], status);
    if (data.detail) return String(data.detail);
    const first = Object.values(data)[0];
    return first === undefined ? `Ошибка сервера (${status})` : errorText(first, status);
  }

  function cookie(name) {
    const hit = document.cookie.split('; ').find((c) => c.startsWith(`${name}=`));
    return hit ? decodeURIComponent(hit.slice(name.length + 1)) : '';
  }

  async function api(method, url, body, retried = false) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), method === 'GET' ? 8000 : 30000);
    const headers = { Accept: 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    // Read the token on every call: Django rotates it on login.
    if (method !== 'GET') headers['X-CSRFToken'] = cookie('csrftoken');
    let res;
    try {
      res = await fetch(url, {
        method, headers, credentials: 'same-origin', signal: ctrl.signal,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (e) {
      throw new ApiError(0, null);
    } finally {
      clearTimeout(timer);
    }
    const isJson = (res.headers.get('content-type') || '').includes('application/json');
    const data = isJson && res.status !== 204 ? await res.json().catch(() => null) : null;
    // 401: the session ended (signed out elsewhere, expired). 403 csrf_failed: the CSRF cookie is stale.
    // Any other 403 is a real "not allowed" (a visitor publishing) and goes to the caller as is.
    const authGone = res.status === 401 || (res.status === 403 && data && data.code === 'csrf_failed');
    if (authGone && method !== 'GET' && !retried && !url.startsWith('/api/auth/')) {
      const me = await api('GET', '/api/auth/me/').catch(() => null); // also sets a fresh csrftoken
      if (me && me.authenticated) return api(method, url, body, true);
      if (me) {
        signedOut();
        const err = new ApiError(401, { detail: 'Сессия закончилась. Войдите снова.' });
        err.authLost = true;
        throw err;
      }
    }
    if (!res.ok) throw new ApiError(res.status, data);
    return data;
  }

  function signedOut() {
    state.user = null;
    state.tickets = [];
    renderAuth();
  }

  /* Event lists come in pages ({count, next, results}); the website wants them whole. */
  async function apiAll(url) {
    const out = [];
    let next = `${url}${url.includes('?') ? '&' : '?'}page_size=100`;
    for (let guard = 0; next && guard < 50; guard += 1) {
      const page = await api('GET', next);
      if (Array.isArray(page)) return page;
      out.push(...page.results);
      const u = page.next ? new URL(page.next, location.href) : null;
      next = u ? u.pathname + u.search : null; // stay on this origin whatever host the server saw
    }
    return out;
  }

  /* Categories go into HTML and style attributes all over the site: accept only plain names and #RRGGBB colours. */
  const HEX = /^#[0-9a-f]{6}$/i;
  const PLAIN = /^[^<>&"]*$/;
  function addCategory(c) {
    if (!c || typeof c.id !== 'string' || CATS[c.id]) return;
    const ok = /^[a-z0-9-]{1,20}$/.test(c.id) && PLAIN.test(c.name || '') && PLAIN.test(c.lead || '')
      && HEX.test(c.color || '') && HEX.test(c.soft || '');
    CATS[c.id] = ok
      ? { name: c.name, color: c.color, soft: c.soft, lead: c.lead || '' }
      : { name: 'Другое', color: '#6B7280', soft: '#ECEEF1', lead: '' };
  }

  async function refresh() {
    const [upcoming, mine, tickets] = await Promise.all([
      apiAll('/api/events/'),
      state.user ? apiAll('/api/events/?mine=1&include_past=1') : Promise.resolve([]),
      state.user ? api('GET', '/api/tickets/') : Promise.resolve([]),
    ]);
    const byId = new Map([...upcoming, ...mine].map((e) => [e.id, e]));
    const missing = [...new Set(tickets.map((t) => t.eventId))].filter((id) => !byId.has(id));
    for (let i = 0; i < missing.length; i += 200) {
      const ids = missing.slice(i, i + 200).map(encodeURIComponent).join(',');
      (await apiAll(`/api/events/?ids=${ids}`)).forEach((e) => byId.set(e.id, e));
    }
    state.events = [...byId.values()];
    state.tickets = tickets;
    // A category created on the server after /api/categories/ was read must not break the page.
    state.events.forEach((e) => { if (!CATS[e.cat]) addCategory({ id: e.cat, ...(e.category || {}) }); });
  }

  function replaceEvent(raw) {
    const i = state.events.findIndex((e) => e.id === raw.id);
    if (i === -1) state.events.push(raw); else state.events[i] = raw;
  }

  /* Re-render the current page with fresh data. */
  function rerender() { window.dispatchEvent(new HashChangeEvent('hashchange')); }

  /* ---------- the Store methods that go to the server ---------- */
  const remoteStore = {
    events() {
      return state.events.map((raw) => Store.hydrate(raw)).sort((a, b) => a.date - b.date || a.startMin - b.startMin);
    },
    event(id) {
      const raw = state.events.find((e) => e.id === id);
      return raw ? Store.hydrate(raw) : undefined;
    },
    tickets() { return state.tickets; },

    /* items: [{ tier, n }]. key: one per checkout, so pressing "Pay" again after a lost reply never buys twice.
       Resolves to the number of tickets bought. */
    async buy(ev, items, holder, key) {
      try {
        const r = await api('POST', '/api/orders/', {
          event: ev.id,
          items: items.map((i) => ({ tier: i.tier.id, qty: i.n })),
          holder,
          idempotency_key: key,
          expected_total: items.reduce((s, i) => s + i.tier.price * i.n, 0),
        });
        const known = new Set(state.tickets.map((t) => t.id));
        state.tickets.push(...r.tickets.filter((t) => !known.has(t.id)));
        replaceEvent(r.event);
        return r.tickets.length;
      } catch (err) {
        if (err.status === 409) {
          // Someone bought the seats first: show the real numbers on the page.
          api('GET', `/api/events/${encodeURIComponent(ev.id)}/`).then(replaceEvent, () => {});
        }
        throw err;
      }
    },

    /* raw: the create form's event. The server picks the id, organizer and photo. Resolves to the saved event. */
    async addEvent(raw) {
      const saved = await api('POST', '/api/events/', {
        title: raw.title, cat: raw.cat, date: raw.date, start: raw.start, end: raw.end,
        venue: raw.venue, address: raw.address, desc: raw.desc,
        art: Number.isInteger(raw.art) ? raw.art : null,
        tiers: raw.tiers.map((t) => ({ name: t.name, price: t.price, total: t.total })),
      });
      state.events.push(saved);
      return saved;
    },
  };

  /* ---------- accounts ---------- */
  Object.assign(Store, {
    user() { return state.user; },

    newOrderKey() {
      if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
      return `k${Date.now().toString(36)}${Math.random().toString(36).slice(2, 12)}`;
    },

    async login(username, password) {
      const r = await api('POST', '/api/auth/login/', { username, password });
      await signedIn(r.user);
    },
    async register(data) {
      const r = await api('POST', '/api/auth/register/', data);
      await signedIn(r.user);
    },
    async logout() {
      await api('POST', '/api/auth/logout/');
      signedOut();
      await refresh().catch(() => {});
      rerender();
      toast('Вы вышли из аккаунта');
    },

    /* Resolves true once the visitor is signed in, false if they close the form. Local mode needs no account. */
    requireAuth(reason) {
      if (!Store.remote || state.user) return Promise.resolve(true);
      return new Promise((resolve) => openAuth(reason, resolve));
    },

    ApiError,
  });

  async function signedIn(user) {
    state.user = user;
    await refresh();
    renderAuth();
  }

  /* done: set when a purchase or publish waits for the sign-in; the header button passes none. */
  function openAuth(reason, done) {
    let mode = 'login';
    let ok = false;
    const m = openModal('', { className: 'auth-modal', onClose: () => { if (done) done(ok); } });

    function field(id, label, type, auto, extra = '') {
      return `<div class="field">
          <label for="${id}">${label}</label>
          <input class="input" id="${id}" name="${id.slice(3)}" type="${type}" autocomplete="${auto}" ${extra}>
        </div>`;
    }
    function render() {
      const reg = mode === 'register';
      m.set(`
        <h2 id="m-title">${reg ? 'Регистрация' : 'Вход'}</h2>
        <p class="muted">${esc(reason || (reg ? 'Аккаунт хранит ваши билеты и события на сервере.' : 'Войдите, чтобы покупать билеты и публиковать события.'))}</p>
        <div class="auth-switch" role="group" aria-label="Вход или регистрация">
          <button type="button" data-mode="login" aria-pressed="${!reg}">Вход</button>
          <button type="button" data-mode="register" aria-pressed="${reg}">Регистрация</button>
        </div>
        <form id="auth-form" novalidate>
          ${field('au-username', 'Логин', 'text', 'username', 'autocapitalize="none" spellcheck="false" maxlength="150" required')}
          ${reg ? field('au-name', 'Имя и фамилия', 'text', 'name', 'maxlength="150"') : ''}
          ${reg ? field('au-email', 'Электронная почта', 'email', 'email', 'maxlength="254" required') : ''}
          ${field('au-password', 'Пароль', 'password', reg ? 'new-password' : 'current-password', 'maxlength="128" required')}
          ${reg ? '<p class="field-hint">Не меньше 8 символов, не только цифры.</p>' : ''}
          ${reg ? `<label class="check auth-role"><input type="checkbox" name="organizer" ${/^#\/(create|organizer)/.test(location.hash) ? 'checked' : ''}>Я организатор: буду публиковать события</label>` : ''}
          <p class="field-error auth-error" id="au-err" role="alert" hidden></p>
          <button class="btn btn-primary btn-lg btn-block" type="submit">${reg ? 'Создать аккаунт' : 'Войти'}</button>
        </form>`);

      m.box.querySelectorAll('[data-mode]').forEach((b) => b.addEventListener('click', () => {
        if (b.dataset.mode !== mode) { mode = b.dataset.mode; render(); }
      }));
      const form = m.box.querySelector('#auth-form');
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const val = (n) => (form.elements[n] ? form.elements[n].value : '');
        const err = m.box.querySelector('#au-err');
        const btn = form.querySelector('[type="submit"]');
        const missing = !val('username').trim() || !val('password') || (mode === 'register' && !val('email').trim());
        if (missing) {
          err.textContent = 'Заполните логин, пароль' + (mode === 'register' ? ' и почту' : '');
          err.hidden = false;
          return;
        }
        btn.disabled = true;
        err.hidden = true;
        try {
          if (mode === 'register') {
            await Store.register({
              username: val('username').trim(), password: val('password'), email: val('email').trim(), name: val('name').trim(),
              role: form.elements.organizer && form.elements.organizer.checked ? 'organizer' : 'visitor',
            });
          } else {
            await Store.login(val('username').trim(), val('password'));
          }
          ok = true;
          const name = state.user.name;
          m.close();
          if (!done) rerender(); // a waiting purchase or publish carries on by itself
          toast(mode === 'register' ? `Аккаунт создан. Здравствуйте, ${name}!` : `Здравствуйте, ${name}!`);
        } catch (ex) {
          err.textContent = ex.message;
          err.hidden = false;
          btn.disabled = false;
        }
      });
    }
    render();
  }

  const ROLES = {
    admin: 'Администратор: управляет всеми событиями и категориями.',
    organizer: 'Организатор: публикует свои события и покупает билеты.',
    visitor: 'Посетитель: покупает билеты. Публиковать события могут организаторы.',
  };

  function openAccount() {
    const u = state.user;
    const m = openModal(`
      <h2 id="m-title">${esc(u.name)}</h2>
      <p class="muted">Логин ${esc(u.username)}${u.email ? `, почта ${esc(u.email)}` : ''}. ${ROLES[u.role] || ''}</p>
      <div class="account-actions">
        <a class="btn btn-outline btn-lg btn-block" href="#/tickets" data-close>Мои билеты</a>
        <a class="btn btn-outline btn-lg btn-block" href="#/organizer" data-close>Кабинет организатора</a>
        <button class="btn btn-primary btn-lg btn-block" type="button" id="logout">Выйти</button>
      </div>`);
    m.box.querySelector('#logout').addEventListener('click', async () => {
      try { await Store.logout(); m.close(); }
      catch (ex) { toast(ex.message); }
    });
  }

  function renderAuth() {
    const btn = document.getElementById('auth-btn');
    if (!btn) return;
    btn.hidden = !Store.remote;
    const u = state.user;
    btn.classList.toggle('is-in', !!u);
    btn.setAttribute('aria-label', u ? `Аккаунт: ${u.name}` : 'Войти');
    btn.querySelector('.auth-text').textContent = u ? u.name : 'Войти';
    btn.querySelector('.auth-initial').textContent = u ? u.name.trim().charAt(0).toUpperCase() : '';
  }

  document.addEventListener('click', (e) => {
    if (!e.target.closest('#auth-btn')) return;
    if (state.user) openAccount(); else openAuth();
  });

  /* Boot: app.js waits for this before its first render. */
  Store.ready = (async () => {
    const me = await api('GET', '/api/auth/me/').catch(() => null);
    if (!me || typeof me.authenticated !== 'boolean') {
      Store.remote = false; // no backend: keep the local demo store
      renderAuth();
      return;
    }
    // The server answered, so purchases must go to it: never fall back to the local store from here on.
    state.user = me.user || null;
    Object.assign(Store, remoteStore);
    Store.remote = true;
    const cats = await api('GET', '/api/categories/').catch(() => []);
    (Array.isArray(cats) ? cats : []).forEach(addCategory);
    let loaded = false;
    for (let attempt = 0; attempt < 2 && !loaded; attempt += 1) {
      try { await refresh(); loaded = true; } catch (e) { /* try once more */ }
    }
    renderAuth();
    if (!loaded) toast('Не удалось загрузить афишу с сервера. Обновите страницу.');
  })();
})();
