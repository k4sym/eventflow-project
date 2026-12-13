/* EventFlow — views and hash router. */
(function () {
  const { CATS, ORG, PHOTOS, Store, dates } = window.EF;
  const orgName = () => (Store.user && Store.user() ? Store.user().name : ORG);
  const { esc, plural, num, money, priceFrom, fmt, catStyle, ticketCard, posterCard, favButton, HEART, poster, posterArt, photoOf, thumb, venueMap, qrSvg, toast, openModal } = window.UI;

  const main = document.getElementById('main');
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

  const ICON = {
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>',
    back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="var(--soft, #D9D0FF)"/><path d="m7 12.5 3.2 3.2L17 9" stroke="#16163A" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    pin: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>',
    cal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="4" y="5" width="16" height="15" rx="3"/><path d="M4 10h16M9 3v4M15 3v4"/></svg>',
    link: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>',
    trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12"/></svg>',
    print: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 9V4h10v5"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v6H7z"/></svg>',
    done: '<svg viewBox="0 0 72 72" aria-hidden="true"><circle cx="36" cy="36" r="34" fill="#B8F0E0"/><path d="m23 37 9 9 17-19" fill="none" stroke="#16163A" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  };

  /* Teardown for the current view (observers etc.), run before the next route renders. */
  const cleanups = [];
  const addCleanup = (fn) => cleanups.push(fn);
  const runCleanups = () => { while (cleanups.length) cleanups.pop()(); };

  /* Re-run fn while the view is open: clocks, the "now" line, countdowns. */
  function everyMinute(fn) {
    const id = setInterval(fn, 30000);
    addCleanup(() => clearInterval(id));
  }

  function downloadIcs(ev) {
    const pad = (n) => String(n).padStart(2, '0');
    const stamp = (min) => {
      const d = new Date(ev.date);
      d.setMinutes(min);
      return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}T${pad(d.getHours())}${pad(d.getMinutes())}00`;
    };
    const text = (s) => String(s).replace(/[\\;,]/g, (m) => `\\${m}`).replace(/\n/g, '\\n');
    const ics = [
      'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//EventFlow//RU', 'BEGIN:VEVENT',
      `UID:${ev.id}@eventflow`,
      `DTSTAMP:${new Date().toISOString().replace(/[-:]/g, '').split('.')[0]}Z`,
      `DTSTART:${stamp(ev.startMin)}`,
      `DTEND:${stamp(ev.endMin)}`,
      `SUMMARY:${text(ev.title)}`,
      `LOCATION:${text([ev.venue, ev.address].filter(Boolean).join(', '))}`,
      'END:VEVENT', 'END:VCALENDAR',
    ].join('\r\n');
    const url = URL.createObjectURL(new Blob([ics], { type: 'text/calendar' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: `eventflow-${ev.id}.ics` });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const nowMinutes = () => { const n = new Date(); return n.getHours() * 60 + n.getMinutes(); };
  const isUpcoming = (e) => e.dayOffset > 0 || (e.dayOffset === 0 && e.endMin > nowMinutes());
  const sum = (arr, f) => arr.reduce((acc, x) => acc + f(x), 0);

  /* =======================================================
     Home
     ======================================================= */
  let homeDay = 0;

  function viewHome() {
    const all = Store.events();
    const days = Array.from({ length: 7 }, (_, i) => {
      const d = dates.addDays(dates.today(), i);
      return { i, d, list: all.filter((e) => e.dayOffset === i) };
    });
    const upcomingAll = all.filter(isUpcoming);
    const capacity = (e) => sum(e.tiers, (t) => t.total);
    // "Main event of the week": the most in-demand upcoming event in the next 7 days.
    const demand = (e) => sum(e.tiers, (t) => t.soldAll);
    const feature = upcomingAll.filter((e) => e.dayOffset <= 6)
      .reduce((best, e) => (!best || demand(e) > demand(best) ? e : best), null);
    const upcoming = upcomingAll.filter((e) => e !== feature).slice(0, 3);
    const catCounts = Object.keys(CATS).map((k) => ({ k, n: all.filter((e) => e.cat === k && isUpcoming(e)).length }));
    const byId = Object.fromEntries(all.map((e) => [e.id, e]));
    const recent = Store.recent().map((id) => byId[id]).filter((e) => e && isUpcoming(e)).slice(0, 3);

    const nowMin = nowMinutes();
    const next = all.find((e) => (e.dayOffset === 0 && e.startMin > nowMin) || e.dayOffset > 0);
    const nextWhen = !next ? '' : next.dayOffset === 0 ? `Дальше сегодня в ${next.start}`
      : next.dayOffset === 1 ? `Завтра в ${next.start}` : `${fmt.short(next.date)} в ${next.start}`;

    const mine = all.filter((e) => e.mine && isUpcoming(e)).slice(0, 3);
    const mineRevenue = sum(mine, (e) => sum(e.tiers, (t) => t.soldAll * t.price));

    main.innerHTML = `
      <section class="hero" aria-labelledby="hero-title">
        <svg class="hero-ridge" viewBox="0 0 1200 300" preserveAspectRatio="xMaxYMin slice" aria-hidden="true">
          <defs>
            <linearGradient id="ridge-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stop-color="#fff" stop-opacity=".09"/>
              <stop offset="1" stop-color="#fff" stop-opacity="0"/>
            </linearGradient>
          </defs>
          <path d="M0 300 L0 230 L60 205 L120 215 L190 160 L240 180 L300 120 L345 145 L400 95 L440 118 L490 60 L530 85 L575 40 L615 72 L660 55 L710 100 L760 80 L820 130 L880 110 L940 150 L1000 125 L1060 165 L1130 140 L1200 170 L1200 300 Z" fill="url(#ridge-fill)"/>
          <path d="M0 230 L60 205 L120 215 L190 160 L240 180 L300 120 L345 145 L400 95 L440 118 L490 60 L530 85 L575 40 L615 72 L660 55 L710 100 L760 80 L820 130 L880 110 L940 150 L1000 125 L1060 165 L1130 140 L1200 170" fill="none" stroke="#fff" stroke-opacity=".22" stroke-width="1.5" stroke-linejoin="round"/>
          <path d="M556 58 L575 40 L596 57 M473 74 L490 60 L506 72 M645 64 L660 55 L678 70" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <div class="wrap hero-head">
          <h1 class="hero-title" id="hero-title">Что сегодня в Алматы</h1>
          <div class="hero-aside">
            <p class="hero-sub">Все события города на одной ленте времени. Выберите вечер и купите билет за минуту.</p>
            ${next ? `
              <a class="hero-next${photoOf(next) ? ' has-photo' : ''}" href="#/event/${esc(next.id)}" style="${catStyle(next.cat)}">
                ${photoOf(next) ? `<img class="hero-next-thumb" src="${esc(thumb(photoOf(next)))}" alt="" decoding="async">` : ''}
                <span class="hero-next-text">
                  <span class="hero-next-when">${nextWhen}</span>
                  <span class="hero-next-title">${esc(next.title)}</span>
                </span>
              </a>` : ''}
          </div>
        </div>
        <div class="wrap">
          <div class="day-tabs" role="tablist" aria-label="Выбор дня">
            ${days.map((d) => `
              <button class="day-tab" role="tab" id="day-${d.i}" data-i="${d.i}" aria-controls="flow" aria-selected="false" tabindex="-1">
                ${fmt.dayLabel(d.d)}<span class="n">${d.list.length}</span>
              </button>`).join('')}
          </div>
        </div>
        <div class="flow-scroller" id="flow" role="tabpanel" tabindex="-1"></div>
        <div class="wrap">
          <div class="flow-legend" aria-hidden="true">
            ${Object.entries(CATS).map(([k, c]) => `<span style="${catStyle(k)}"><i></i>${c.name}</span>`).join('')}
          </div>
        </div>
      </section>

      <section class="wrap section" aria-labelledby="soon-title">
        <div class="section-head">
          <h2 class="h2" id="soon-title">Ближайшие события</h2>
          <a class="link-more" href="#/events">Вся афиша</a>
        </div>
        <div class="soon">
          ${feature ? `
            <a class="feature" href="#/event/${esc(feature.id)}" style="${catStyle(feature.cat)}">
              ${posterArt(feature)}
              <div class="feature-date" aria-hidden="true">
                <span class="feature-day">${feature.date.getDate()}</span>
                <span>${fmt.monthGen(feature.date)}</span>
              </div>
              <div class="feature-body">
                <span class="feature-tag">Главное на неделе</span>
                <h3>${esc(feature.title)}</h3>
                <div class="feature-meta">
                  <span>${fmt.long(feature.date)}, ${feature.start}</span>
                  <span>${esc(feature.venue)}</span>
                </div>
                <span class="feature-price">${priceFrom(feature)}</span>
              </div>
            </a>` : ''}
          <div class="soon-list">${upcoming.map((e) => ticketCard(e)).join('')}</div>
        </div>
      </section>

      ${recent.length ? `
        <section class="wrap section" aria-labelledby="recent-title" id="recent">
          <div class="section-head">
            <h2 class="h2" id="recent-title">Вы смотрели</h2>
            <button class="link-more link-btn" type="button" id="recent-clear">Очистить</button>
          </div>
          <div class="grid">${recent.map((e) => ticketCard(e)).join('')}</div>
        </section>` : ''}

      <section class="wrap section" aria-labelledby="cats-title">
        <div class="section-head"><h2 class="h2" id="cats-title">По интересам</h2></div>
        <div class="cats">
          ${catCounts.map(({ k, n }) => `
            <a class="cat-link${PHOTOS[k] ? ' has-photo' : ''}" href="#/events?cat=${k}" style="${catStyle(k)}">
              ${PHOTOS[k] ? `<span class="cat-photo"><img src="${esc(thumb(PHOTOS[k]))}" alt="" loading="lazy" decoding="async" onload="this.classList.add('is-loaded')"></span>` : ''}
              <strong>${CATS[k].name}</strong>
              <span>${n} ${plural(n, ['событие', 'события', 'событий'])}</span>
            </a>`).join('')}
        </div>
      </section>

      <section class="wrap section" aria-labelledby="org-title">
        <div class="org-band">
          <div>
            <h2 class="h2" id="org-title">Проводите события?</h2>
            <p>Опубликуйте событие за пять минут. Продажи, списки гостей и проверка билетов на входе в одном кабинете.</p>
            <ul class="org-list">
              ${['Несколько тарифов и лимиты мест', 'Продажи и выручка в реальном времени', 'Электронные билеты с QR-кодом'].map((t) => `
                <li><svg viewBox="0 0 22 22" aria-hidden="true"><circle cx="11" cy="11" r="11" fill="#D9D0FF"/><path d="m6.5 11.3 3 3 6-6.3" fill="none" stroke="#16163A" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>${t}</li>`).join('')}
            </ul>
            <div class="org-actions">
              <a class="btn btn-primary" href="#/create">Создать событие</a>
              <a class="btn btn-outline" href="#/organizer">Открыть кабинет</a>
            </div>
          </div>
          ${mine.length ? `
            <a class="org-peek" href="#/organizer" aria-label="Кабинет организатора: продажи ${esc(orgName())}">
              <div class="peek-head"><strong>${esc(orgName())}</strong><span>Продажи сейчас</span></div>
              ${mine.map((e) => {
                const s = sum(e.tiers, (t) => t.soldAll), total = capacity(e);
                const pct = total ? Math.round((s / total) * 100) : 0;
                return `
                  <div class="peek-row" style="${catStyle(e.cat)}">
                    <div class="peek-title"><span>${esc(e.title)}</span><span>${pct}%</span></div>
                    <div class="peek-bar"><i style="width:${pct}%"></i></div>
                    <div class="peek-num">${num(s)} из ${num(total)}, ${fmt.short(e.date)}</div>
                  </div>`;
              }).join('')}
              <div class="peek-foot"><span>Выручка по этим событиям</span><strong>${num(mineRevenue)} ₸</strong></div>
            </a>` : ''}
        </div>
      </section>`;

    const tabs = $$('.day-tab', main);
    tabs.forEach((t) => t.addEventListener('click', () => selectDay(+t.dataset.i, days)));
    $('.day-tabs', main).addEventListener('keydown', (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      const i = homeDay + step;
      if (i < 0 || i >= days.length) return;
      e.preventDefault();
      selectDay(i, days);
      tabs[i].focus();
    });
    selectDay(homeDay, days);
    const clear = $('#recent-clear');
    if (clear) clear.addEventListener('click', () => {
      Store.clearRecent();
      $('#recent').remove();
      $('#cats-title').focus({ preventScroll: true });
      toast('История просмотров очищена');
    });
    enableDragScroll($('#flow'));
    everyMinute(tickFlow);
  }

  /* Grab-and-drag the timeline with a mouse; a drag never counts as a click on a capsule. */
  function enableDragScroll(el) {
    let drag = null;
    const end = () => {
      if (drag && drag.moved) {
        el.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); }, { capture: true, once: true });
      }
      drag = null;
      el.classList.remove('is-dragging');
    };
    el.addEventListener('dragstart', (e) => e.preventDefault());
    el.addEventListener('pointerdown', (e) => {
      if (e.pointerType !== 'mouse' || e.button !== 0 || el.scrollWidth <= el.clientWidth) return;
      drag = { x: e.clientX, left: el.scrollLeft, moved: false };
    });
    el.addEventListener('pointermove', (e) => {
      if (!drag) return;
      const dx = e.clientX - drag.x;
      if (!drag.moved && Math.abs(dx) > 5) { drag.moved = true; el.classList.add('is-dragging'); }
      if (drag.moved) el.scrollLeft = drag.left - dx;
    });
    el.addEventListener('pointerup', end);
    el.addEventListener('pointerleave', end);
    const sync = () => el.classList.toggle('can-drag', el.scrollWidth > el.clientWidth);
    sync();
    window.addEventListener('resize', sync);
    addCleanup(() => window.removeEventListener('resize', sync));
  }

  function selectDay(i, days) {
    homeDay = i;
    $$('.day-tab', main).forEach((t) => {
      const on = +t.dataset.i === i;
      t.setAttribute('aria-selected', on);
      t.tabIndex = on ? 0 : -1;
    });
    $('#flow').setAttribute('aria-labelledby', `day-${i}`);
    renderFlow(days[i]);
  }

  /* The signature element: one evening as a strip of time, 10:00 → 04:00. */
  const FLOW_START = 10 * 60, FLOW_END = 28 * 60;
  const flowPct = (m) => ((Math.min(Math.max(m, FLOW_START), FLOW_END) - FLOW_START) / (FLOW_END - FLOW_START)) * 100;
  const hhmm = (m) => `${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;

  /* Moves the "now" line and greys out finished events without re-rendering the timeline. */
  function tickFlow() {
    const flow = $('#flow');
    const body = flow && $('.flow-body', flow);
    if (!body || flow.dataset.today !== '1') return;
    const n = nowMinutes();
    let line = $('.now', body);
    if (n < FLOW_START || n > FLOW_END) { if (line) line.remove(); return; }
    if (!line) {
      $('.flow-lines', body).insertAdjacentHTML('afterend', '<div class="now"><span></span></div>');
      line = $('.now', body);
    }
    line.style.left = `${flowPct(n)}%`;
    line.firstElementChild.textContent = `Сейчас ${hhmm(n)}`;
    $$('.cap', body).forEach((c) => c.classList.toggle('past', +c.dataset.end <= n));
  }

  function renderFlow(day) {
    const START = FLOW_START, END = FLOW_END, LANE = 64;
    $('#hero-title').textContent = `Что ${fmt.dayIn(day.d)} в Алматы`;

    const flow = $('#flow');
    flow.dataset.today = day.i === 0 ? '1' : '0';
    if (!day.list.length) {
      flow.innerHTML = `
        <div class="wrap"><div class="flow-empty">
          <p>На этот день событий пока нет.</p>
          <a class="btn btn-light" href="#/events">Открыть всю афишу</a>
        </div></div>`;
      return;
    }

    const pct = flowPct;
    const list = [...day.list].sort((a, b) => a.startMin - b.startMin);
    const lanes = [];
    const placed = list.map((e) => {
      const effEnd = Math.max(e.endMin, e.startMin + 105); // short events still need room for a label
      let lane = lanes.findIndex((end) => end <= e.startMin);
      if (lane === -1) { lane = lanes.length; lanes.push(effEnd); } else lanes[lane] = effEnd;
      return { e, lane };
    });

    let ticks = '';
    for (let h = 10; h <= 28; h += 2) {
      const cls = h === 10 ? 'first' : h === 28 ? 'last' : '';
      ticks += `<span class="tick ${cls}" style="left:${pct(h * 60)}%">${String(h % 24).padStart(2, '0')}:00</span>`;
    }

    let now = '';
    const isToday = day.i === 0;
    const n = nowMinutes();
    if (isToday && n >= START && n <= END) {
      now = `<div class="now" style="left:${pct(n)}%"><span>Сейчас ${hhmm(n)}</span></div>`;
    }

    const caps = placed.map(({ e, lane }, idx) => {
      const past = isToday && e.endMin <= n;
      const left = pct(e.startMin), width = pct(e.endMin) - left;
      return `
        <a class="cap${past ? ' past' : ''}" href="#/event/${esc(e.id)}" data-end="${e.endMin}"
           style="left:${left}%;width:${width}%;top:${lane * LANE}px;--i:${idx};${catStyle(e.cat)}"
           aria-label="${esc(e.title)}, ${e.start}–${e.end}, ${esc(e.venue)}${past ? ', уже закончилось' : ''}">
          <span class="cap-time">${e.start}–${e.end}</span>
          <span class="cap-title">${esc(e.title)}</span>
        </a>`;
    }).join('');

    flow.innerHTML = `
      <div class="flow">
        <div class="flow-ruler" aria-hidden="true">${ticks}</div>
        <div class="flow-body" style="height:${lanes.length * LANE - 12}px">
          <div class="flow-lines"></div>
          ${now}${caps}
        </div>
      </div>`;

    // On narrow screens, bring "now" into view.
    const line = $('.now', flow);
    if (line && flow.scrollWidth > flow.clientWidth) {
      flow.scrollLeft = Math.max(0, line.offsetLeft - flow.clientWidth * 0.25);
    } else {
      flow.scrollLeft = 0;
    }
  }

  /* =======================================================
     Afisha
     ======================================================= */
  const filt = { q: '', cats: new Set(), when: 'all', free: false, favs: false, sort: 'date', view: savedView() };
  /* Afisha layout: ticket cards (compact) or poster cards (photo first). A preference, so it is remembered. */
  function savedView() { try { return localStorage.getItem('ef_view') === 'posters' ? 'posters' : 'tickets'; } catch (e) { return 'tickets'; } }
  const cardOf = (e) => (filt.view === 'posters' ? posterCard(e) : ticketCard(e));
  const gridCls = () => (filt.view === 'posters' ? 'grid pgrid' : 'grid');
  const VIEWS = [
    ['tickets', 'Билеты', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5" width="18" height="6" rx="2"/><rect x="3" y="13" width="18" height="6" rx="2"/></svg>'],
    ['posters', 'Афиши', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="4" width="8" height="16" rx="2"/><rect x="13" y="4" width="8" height="16" rx="2"/></svg>'],
  ];
  const SORTS = [['date', 'По дате'], ['price', 'Дешевле'], ['popular', 'Популярные']];
  const minPrice = (e) => Math.min(...e.tiers.map((t) => t.price));
  const soldOf = (e) => sum(e.tiers, (t) => t.soldAll);

  function matches(e, favs) {
    if (filt.favs && !favs.has(e.id)) return false;
    if (filt.cats.size && !filt.cats.has(e.cat)) return false;
    if (filt.free && Math.min(...e.tiers.map((t) => t.price)) > 0) return false;
    if (filt.when.startsWith('d') && e.dayOffset !== +filt.when.slice(1)) return false;
    if (filt.when === 'weekend' && !(e.dayOffset <= 6 && [0, 6].includes(e.date.getDay()))) return false;
    if (filt.q) {
      const hay = `${e.title} ${e.venue} ${e.organizer} ${CATS[e.cat].name}`.toLowerCase();
      if (!hay.includes(filt.q.toLowerCase().trim())) return false;
    }
    return true;
  }

  function viewEvents(params) {
    const cat = params.get('cat');
    if (cat && CATS[cat]) filt.cats = new Set([cat]);
    filt.favs = params.get('favs') === '1';
    const upcoming = Store.events().filter(isUpcoming);
    const week = Array.from({ length: 7 }, (_, i) => {
      const date = dates.addDays(dates.today(), i);
      return { i, date, n: upcoming.filter((e) => e.dayOffset === i).length };
    });

    main.innerHTML = `
      <section class="wrap page-head" id="afisha-head">
        <h1 id="afisha-title">Афиша</h1>
        <p class="lead" id="afisha-lead">${AFISHA_LEAD}</p>
      </section>
      <section class="wrap filters" aria-label="Фильтры">
        <div class="search">
          ${ICON.search}
          <label class="sr" for="q">Поиск по афише</label>
          <input id="q" class="input" type="search" placeholder="Название, место или организатор" value="${esc(filt.q)}" autocomplete="off">
        </div>
        <div class="chips" role="group" aria-label="Категории">
          ${Object.entries(CATS).map(([k, c]) => `
            <button class="chip" type="button" data-cat="${k}" aria-pressed="${filt.cats.has(k)}" style="${catStyle(k)}"><span class="dot"></span>${c.name}</button>`).join('')}
        </div>
        <div class="filters-row">
          <div class="week" role="group" aria-label="Когда">
            <button class="wk wk-wide" type="button" data-when="all" aria-pressed="${filt.when === 'all'}">Все даты</button>
            ${week.map((d) => `
              <button class="wk" type="button" data-when="d${d.i}" aria-pressed="${filt.when === `d${d.i}`}"
                aria-label="${fmt.dayName(d.date)}, ${fmt.dateGen(d.date)}: ${d.n} ${plural(d.n, ['событие', 'события', 'событий'])}" ${d.n ? '' : 'disabled'}>
                <span class="wk-wd">${d.i === 0 ? 'сегодня' : fmt.wdShort(d.date)}</span>
                <span class="wk-d">${d.date.getDate()}</span>
                <span class="wk-dots" aria-hidden="true">${'<i></i>'.repeat(Math.min(d.n, 4))}</span>
              </button>`).join('')}
            <button class="wk wk-wide" type="button" data-when="weekend" aria-pressed="${filt.when === 'weekend'}">Выходные</button>
          </div>
          <div class="filters-toggles">
            <button class="chip chip-fav" type="button" id="favs" aria-pressed="${filt.favs}">${HEART}Избранное <span class="chip-n" id="fav-n">${Store.favs().length}</span></button>
            <label class="check"><input type="checkbox" id="free" ${filt.free ? 'checked' : ''}>Только бесплатные</label>
          </div>
        </div>
      </section>
      <section class="wrap results" aria-label="Результаты">
        <div class="results-bar">
          <p class="results-meta" id="meta" aria-live="polite"></p>
          <div class="results-tools">
            <div class="sort" role="group" aria-label="Сортировка">
              ${SORTS.map(([k, name]) => `<button type="button" data-sort="${k}" aria-pressed="${filt.sort === k}">${name}</button>`).join('')}
            </div>
            <div class="sort view-toggle" role="group" aria-label="Вид карточек">
              ${VIEWS.map(([k, name, icon]) => `<button type="button" data-view="${k}" aria-pressed="${filt.view === k}" title="${name}">${icon}<span>${name}</span></button>`).join('')}
            </div>
          </div>
        </div>
        <div id="results"></div>
      </section>`;

    $('#q').addEventListener('input', (e) => { filt.q = e.target.value; renderResults(); });
    $('#free').addEventListener('change', (e) => { filt.free = e.target.checked; renderResults(); });
    $('#favs').addEventListener('click', (e) => {
      filt.favs = !filt.favs;
      e.currentTarget.setAttribute('aria-pressed', filt.favs);
      markNav(filt.favs ? 'favs' : 'events');
      renderResults();
    });
    $$('[data-cat]', main).forEach((b) => b.addEventListener('click', () => {
      const k = b.dataset.cat;
      filt.cats.has(k) ? filt.cats.delete(k) : filt.cats.add(k);
      b.setAttribute('aria-pressed', filt.cats.has(k));
      renderResults();
    }));
    $$('[data-view]', main).forEach((b) => b.addEventListener('click', () => {
      filt.view = b.dataset.view;
      try { localStorage.setItem('ef_view', filt.view); } catch (e) { /* private mode: keep it for this visit */ }
      $$('[data-view]', main).forEach((x) => x.setAttribute('aria-pressed', x === b));
      renderResults();
    }));
    $$('[data-sort]', main).forEach((b) => b.addEventListener('click', () => {
      filt.sort = b.dataset.sort;
      $$('[data-sort]', main).forEach((x) => x.setAttribute('aria-pressed', x === b));
      renderResults();
    }));
    $$('[data-when]', main).forEach((b) => b.addEventListener('click', () => {
      filt.when = b.dataset.when;
      $$('[data-when]', main).forEach((x) => x.setAttribute('aria-pressed', x === b));
      renderResults();
    }));
    renderResults();
  }

  const AFISHA_LEAD = 'Концерты, лекции, выставки и встречи в Алматы на ближайшие недели.';

  /* With exactly one category picked, the page head takes that category's name and colour. */
  function updateAfishaHead() {
    const head = $('#afisha-head');
    const one = filt.cats.size === 1 ? [...filt.cats][0] : null;
    head.classList.toggle('is-cat', !!one);
    head.style.cssText = one ? `${catStyle(one)}${PHOTOS[one] ? `;--photo:url('${new URL(thumb(PHOTOS[one]), location.href).href}')` : ''}` : '';
    head.classList.toggle('has-photo', !!(one && PHOTOS[one]));
    $('#afisha-title').textContent = one ? CATS[one].name : 'Афиша';
    $('#afisha-lead').textContent = one ? CATS[one].lead : AFISHA_LEAD;
  }

  function renderResults() {
    updateAfishaHead();
    const favs = new Set(Store.favs());
    const list = Store.events().filter(isUpcoming).filter((e) => matches(e, favs));
    $('#fav-n').textContent = favs.size;
    const onlyFavs = filt.favs && !favs.size;
    const n = list.length;
    $('#meta').textContent = n ? `${n} ${plural(n, ['событие', 'события', 'событий'])}` : '';
    // Sorted by price or popularity, day groups would scatter: show one flat grid instead.
    if (n && filt.sort !== 'date') {
      const sorted = [...list].sort(filt.sort === 'price'
        ? (a, b) => minPrice(a) - minPrice(b) || a.date - b.date
        : (a, b) => soldOf(b) - soldOf(a) || a.date - b.date);
      $('#results').innerHTML = `<div class="${gridCls()}">${sorted.map(cardOf).join('')}</div>`;
      return;
    }
    const groups = [];
    list.forEach((e) => {
      const last = groups[groups.length - 1];
      if (last && last.key === e.dayOffset) last.items.push(e);
      else groups.push({ key: e.dayOffset, date: e.date, items: [e] });
    });
    $('#results').innerHTML = n
      ? groups.map((g) => `
          <section class="day-group" aria-labelledby="dg-${g.key}">
            <h2 class="day-head" id="dg-${g.key}">
              <span class="day-name">${fmt.dayName(g.date)}</span>
              <span class="day-date">${g.key <= 1 ? fmt.long(g.date) : fmt.dateGen(g.date)}</span>
              <span class="day-count">${g.items.length} ${plural(g.items.length, ['событие', 'события', 'событий'])}</span>
            </h2>
            <div class="${gridCls()}">${g.items.map(cardOf).join('')}</div>
          </section>`).join('')
      : `<div class="empty">
           <h2>${onlyFavs ? 'В избранном пока пусто' : 'Ничего не нашлось'}</h2>
           <p>${onlyFavs ? 'Нажмите на сердечко на карточке события, и оно появится здесь.' : 'Попробуйте другую дату или категорию. Можно сбросить фильтры и посмотреть всю афишу.'}</p>
           <button class="btn btn-primary" type="button" id="reset">${onlyFavs ? 'Показать всю афишу' : 'Сбросить фильтры'}</button>
         </div>`;
    const reset = $('#reset');
    if (reset) reset.addEventListener('click', () => {
      Object.assign(filt, { q: '', cats: new Set(), when: 'all', free: false, favs: false, sort: 'date' });
      if (location.hash !== '#/events') location.hash = '#/events';
      else viewEvents(new URLSearchParams());
    });
  }

  /* =======================================================
     Event page
     ======================================================= */
  function viewEvent(id) {
    const ev = Store.event(id);
    if (!ev) return viewNotFound();
    runCleanups(); // re-render after a purchase
    document.title = `${ev.title} — EventFlow`;
    Store.addRecent(ev.id);
    const nativeShare = !!navigator.share && window.matchMedia('(pointer: coarse)').matches;

    const free = ev.tiers.every((t) => t.price === 0);
    const qty = Object.fromEntries(ev.tiers.map((t) => [t.id, 0]));
    const similar = Store.events().filter((e) => e.id !== ev.id && e.cat === ev.cat && isUpcoming(e)).slice(0, 3);
    const ended = !isUpcoming(ev);
    const totalLeft = sum(ev.tiers, (t) => t.left);

    const tierRow = (t) => {
      const out = t.left <= 0;
      const meta = out ? 'распродано' : `осталось ${num(t.left)}`;
      return `
        <div class="tier" data-tier="${esc(t.id)}">
          <div>
            <div class="tier-name">${esc(t.name)}</div>
            <div class="tier-meta${!out && t.left <= 10 ? ' low' : ''}">${money(t.price)}, ${meta}</div>
            <div class="tier-bar${!out && t.left <= 10 ? ' low' : ''}" aria-hidden="true"><i style="width:${Math.min(100, Math.round((t.soldAll / t.total) * 100))}%"></i></div>
          </div>
          <div class="stepper">
            <button type="button" data-act="dec" aria-label="Убрать билет «${esc(t.name)}»" disabled>−</button>
            <output aria-live="polite">0</output>
            <button type="button" data-act="inc" aria-label="Добавить билет «${esc(t.name)}»" ${out || ended ? 'disabled' : ''}>+</button>
          </div>
        </div>`;
    };

    main.innerHTML = `
      <div class="wrap">
        <a class="back-link" href="#/events">${ICON.back}Вся афиша</a>
        ${poster(ev, 'h1', whenChip(ev))}
        <div class="event-layout">
          <div>
            <dl class="facts">
              <div class="fact"><dt>Когда</dt><dd>${fmt.long(ev.date)}<br>${ev.start}–${ev.end}</dd></div>
              <div class="fact"><dt>Где</dt><dd>${esc(ev.venue)}<br><span class="muted">${esc(ev.address)}</span></dd></div>
              <div class="fact"><dt>Организатор</dt><dd>${esc(ev.organizer)}</dd></div>
            </dl>
            <div class="event-actions">
              ${favButton(ev, true)}
              <button class="btn btn-sm btn-soft" type="button" id="ics">${ICON.cal}Добавить в календарь</button>
              <button class="btn btn-sm btn-soft" type="button" id="share">${ICON.link}${nativeShare ? 'Поделиться' : 'Скопировать ссылку'}</button>
            </div>
            <div class="prose">
              <h2>О событии</h2>
              ${ev.desc.map((p) => `<p>${esc(p)}</p>`).join('')}
            </div>
            <section class="venue" aria-labelledby="venue-title" style="${catStyle(ev.cat)}">
              <h2 id="venue-title">Как добраться</h2>
              <div class="venue-card">
                ${venueMap(ev)}
                <div class="venue-info">
                  <div>
                    <strong>${esc(ev.venue)}</strong>
                    ${ev.address ? `<span class="muted">${esc(ev.address)}</span>` : ''}
                  </div>
                  <a class="btn btn-sm btn-soft" href="https://2gis.kz/almaty/search/${encodeURIComponent(ev.address || ev.venue)}" target="_blank" rel="noopener">${ICON.pin}Маршрут в 2ГИС</a>
                </div>
              </div>
              <p class="venue-note">Схема условная. Ориентир как везде в Алматы: горы на юге.</p>
            </section>
          </div>
          <aside class="panel" aria-labelledby="panel-title">
            <h2 id="panel-title">${free ? 'Регистрация' : 'Билеты'}</h2>
            ${ev.tiers.map(tierRow).join('')}
            <div class="total"><span id="total-label">Итого</span><strong id="total">0 ₸</strong></div>
            <button class="btn btn-primary btn-lg btn-block" type="button" id="buy" disabled>${free ? 'Зарегистрироваться' : 'Купить билеты'}</button>
            <p class="panel-note">${ended ? 'Событие уже закончилось.' : free ? 'Вход свободный, но число мест ограничено.' : 'Электронный билет появится сразу после оплаты.'}</p>
          </aside>
        </div>
        ${similar.length ? `
          <section class="similar" aria-labelledby="similar-title">
            <h2 class="h2" id="similar-title">Похожие события</h2>
            <div class="grid">${similar.map((e) => ticketCard(e)).join('')}</div>
          </section>` : '<div class="similar"></div>'}
      </div>
      ${ended ? '' : `
        <div class="buybar" id="buybar">
          <div class="buybar-info">
            <strong>${priceFrom(ev)}</strong>
            <span>${totalLeft > 0 ? `осталось ${num(totalLeft)} ${plural(totalLeft, ['место', 'места', 'мест'])}` : 'билеты распроданы'}</span>
          </div>
          <button class="btn btn-primary" type="button" id="to-panel" ${totalLeft > 0 ? '' : 'disabled'}>${free ? 'Зарегистрироваться' : 'Выбрать билеты'}</button>
        </div>`}`;

    const panel = $('.panel', main);
    $('.poster', main).style.viewTransitionName = 'ev-poster';
    everyMinute(tickCountdowns);

    $('#ics').addEventListener('click', () => { downloadIcs(ev); toast('Файл для календаря скачан'); });
    $('#share').addEventListener('click', () => {
      const ok = () => toast('Ссылка скопирована');
      const fail = () => toast('Не удалось скопировать. Возьмите адрес из строки браузера');
      if (nativeShare) navigator.share({ title: ev.title, text: `${ev.title}, ${fmt.whenShort(ev)}`, url: location.href }).catch(() => {});
      else if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(ok, fail);
      else fail();
    });

    const buybar = $('#buybar');
    if (buybar) {
      $('#to-panel').addEventListener('click', () => {
        panel.scrollIntoView({ behavior: 'smooth', block: 'center' });
        const first = $('[data-act="inc"]:not(:disabled)', panel);
        if (first) first.focus({ preventScroll: true });
      });
      const io = new IntersectionObserver(([entry]) => buybar.classList.toggle('is-hidden', entry.isIntersecting), { threshold: 0.2 });
      io.observe(panel);
      addCleanup(() => io.disconnect());
    }
    function sync() {
      let count = 0, total = 0;
      ev.tiers.forEach((t) => { count += qty[t.id]; total += qty[t.id] * t.price; });
      ev.tiers.forEach((t) => {
        const row = $(`[data-tier="${CSS.escape(t.id)}"]`, panel);
        const q = qty[t.id];
        $('output', row).textContent = q;
        $('[data-act="dec"]', row).disabled = q === 0;
        // Up to 10 tickets per order in total, and never more than are left.
        $('[data-act="inc"]', row).disabled = ended || q >= t.left || count >= 10;
      });
      $('#total-label').textContent = count ? `Итого, ${count} ${plural(count, ['билет', 'билета', 'билетов'])}` : 'Итого';
      $('#total').textContent = count === 0 ? '—' : total === 0 ? 'Бесплатно' : money(total);
      $('#buy').disabled = count === 0;
    }
    panel.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-act]');
      if (!btn) return;
      const id = btn.closest('[data-tier]').dataset.tier;
      qty[id] += btn.dataset.act === 'inc' ? 1 : -1;
      sync();
    });
    $('#buy').addEventListener('click', () => checkout(ev, qty));
    sync();
  }

  async function checkout(ev, qty) {
    if (!(await Store.requireAuth('Войдите или создайте аккаунт, чтобы купить билеты.'))) return;
    const me = Store.user ? Store.user() : null;
    const items = ev.tiers.filter((t) => qty[t.id] > 0).map((t) => ({ tier: t, n: qty[t.id] }));
    const total = sum(items, (i) => i.tier.price * i.n);
    const free = total === 0;
    let bought = 0, stale = false;
    const orderKey = Store.newOrderKey ? Store.newOrderKey() : null;

    const m = openModal(`
      ${photoOf(ev) ? `<div class="co-cover" style="${catStyle(ev.cat)}" aria-hidden="true"><img src="${esc(photoOf(ev))}" alt="" decoding="async"></div>` : ''}
      <h2 id="m-title">${free ? 'Регистрация' : 'Покупка билетов'}</h2>
      <p class="muted">${esc(ev.title)}</p>
      <div class="order-lines">
        ${items.map((i) => `<div><span>${esc(i.tier.name)} × ${i.n}</span><span>${money(i.tier.price * i.n)}</span></div>`).join('')}
        <div class="order-total"><span>Итого</span><span>${free ? 'Бесплатно' : money(total)}</span></div>
      </div>
      <form id="co" novalidate>
        <div class="field">
          <label for="co-name">Имя и фамилия</label>
          <input class="input" id="co-name" autocomplete="name" aria-describedby="co-name-err" value="${me ? esc(me.name) : ''}">
          <span class="field-error" id="co-name-err" hidden></span>
        </div>
        <div class="field">
          <label for="co-email">Электронная почта</label>
          <input class="input" id="co-email" type="email" autocomplete="email" aria-describedby="co-email-err" value="${me ? esc(me.email) : ''}">
          <span class="field-error" id="co-email-err" hidden></span>
        </div>
        <p class="field-error co-error" id="co-err" role="alert" hidden></p>
        <button class="btn btn-primary btn-lg btn-block" type="submit">${free ? 'Зарегистрироваться' : `Оплатить ${money(total)}`}</button>
        <p class="panel-note">Демо-версия: оплата не проводится, ${Store.remote ? 'билеты сохраняются в вашем аккаунте' : 'данные остаются в вашем браузере'}.</p>
      </form>`, {
      onClose() { if ((bought || stale) && location.hash === `#/event/${ev.id}`) viewEvent(ev.id); },
    });

    $('#co', m.box).addEventListener('submit', async (e) => {
      e.preventDefault();
      const submit = $('#co [type="submit"]', m.box), coErr = $('#co-err', m.box);
      if (submit.disabled) return;
      const name = $('#co-name', m.box), email = $('#co-email', m.box);
      const errors = [
        [name, !name.value.trim() ? 'Укажите имя: оно будет напечатано на билете' : ''],
        [email, !/^\S+@\S+\.\S+$/.test(email.value.trim()) ? 'Проверьте адрес почты, например name@mail.kz' : ''],
      ];
      let firstBad = null;
      errors.forEach(([input, msg]) => {
        const err = $(`#${input.id}-err`, m.box);
        err.textContent = msg; err.hidden = !msg;
        input.setAttribute('aria-invalid', !!msg);
        if (msg && !firstBad) firstBad = input;
      });
      if (firstBad) { firstBad.focus(); return; }

      submit.disabled = true;
      coErr.hidden = true;
      try {
        bought = await Store.buy(ev, items, { name: name.value.trim(), email: email.value.trim() }, orderKey);
      } catch (err) {
        submit.disabled = false;
        if (err.authLost) { m.close(); checkout(ev, qty); return; } // sign in again, then the same checkout
        if (err.status === 409) stale = true;
        coErr.textContent = err.status === 409 ? `${err.message}. Закройте окно и выберите другое количество.`
          : err.status === 401 ? 'Сессия закончилась. Войдите снова.' : err.message || 'Не удалось оформить заказ';
        coErr.hidden = false;
        return;
      }
      updateBadge();
      const saved = bought === 1 ? 'Билет сохранён' : `${bought} ${plural(bought, ['билет', 'билета', 'билетов'])} сохранены`;
      m.set(`
        <div class="success">
          ${ICON.done}
          <h2 id="m-title">${free ? 'Вы зарегистрированы' : 'Оплачено'}</h2>
          <p>${saved} в разделе «Мои билеты». Покажите QR-код на входе.</p>
          <a class="btn btn-primary btn-lg btn-block" href="#/tickets" data-close>Открыть мои билеты</a>
          <button class="btn btn-outline btn-lg btn-block" type="button" data-close>Закрыть</button>
        </div>`);
    });
  }

  /* =======================================================
     My tickets
     ======================================================= */
  function viewTickets() {
    const byId = Object.fromEntries(Store.events().map((e) => [e.id, e]));
    const list = Store.tickets()
      .map((t) => ({ t, e: byId[t.eventId] }))
      .filter((x) => x.e)
      .sort((a, b) => a.e.date - b.e.date || a.e.startMin - b.e.startMin);

    if (!list.length) {
      main.innerHTML = `
        <section class="wrap page-head"><h1>Мои билеты</h1></section>
        <section class="wrap results" style="${catStyle('music')}">
          <div class="empty">
            <svg class="empty-art" viewBox="0 0 200 110" aria-hidden="true">
              <g transform="rotate(-7 100 55)">
                <path d="M22 22h156a8 8 0 0 1 8 8v14a11 11 0 0 0 0 22v14a8 8 0 0 1-8 8H22a8 8 0 0 1-8-8V66a11 11 0 0 0 0-22V30a8 8 0 0 1 8-8z" fill="var(--soft)" stroke="var(--ink)" stroke-width="2.5"/>
                <path d="M62 26v58" stroke="var(--ink)" stroke-width="2.5" stroke-dasharray="5 6" stroke-linecap="round"/>
                <path d="M80 44h70M80 58h46" stroke="var(--ink)" stroke-width="2.5" stroke-linecap="round" opacity=".45"/>
                <circle cx="38" cy="55" r="9" fill="var(--c)"/>
              </g>
            </svg>
            <h2>Билетов пока нет</h2>
            <p>Выберите событие в афише. После покупки билет с QR-кодом появится здесь.</p>
            <a class="btn btn-primary" href="#/events">Открыть афишу</a>
          </div>
        </section>`;
      return;
    }

    // One section per event, its tickets inside.
    const groups = [];
    list.forEach(({ t, e }) => {
      const g = groups.find((x) => x.e.id === e.id);
      if (g) g.tickets.push(t); else groups.push({ e, tickets: [t] });
    });

    main.innerHTML = `
      <section class="wrap page-head">
        <div class="page-head-row">
          <div>
            <h1>Мои билеты</h1>
            <p class="lead">${list.length} ${plural(list.length, ['билет', 'билета', 'билетов'])} на ${groups.length} ${plural(groups.length, ['событие', 'события', 'событий'])}. Покажите QR-код на входе с телефона или возьмите распечатку.</p>
          </div>
          <button class="btn btn-soft no-print" type="button" id="print">${ICON.print}Распечатать</button>
        </div>
      </section>
      <div class="wrap tgroups">
        ${groups.map(({ e, tickets }) => {
          return `
          <section class="tgroup" style="${catStyle(e.cat)}" aria-labelledby="tg-${esc(e.id)}">
            <header class="tgroup-head">
              <div class="tgroup-id">
                ${photoOf(e) ? `<img class="tgroup-thumb" src="${esc(thumb(photoOf(e)))}" alt="" loading="lazy" decoding="async">` : ''}
                <div>
                ${whenChip(e)}
                <h2 id="tg-${esc(e.id)}"><a href="#/event/${esc(e.id)}">${esc(e.title)}</a></h2>
                <p class="tgroup-meta">${fmt.long(e.date)}, ${e.start}–${e.end}<br>${esc(e.venue)}${e.address ? `, ${esc(e.address)}` : ''}</p>
                </div>
              </div>
              <div class="tgroup-actions">
                <a class="btn btn-sm btn-soft" href="https://2gis.kz/almaty/search/${encodeURIComponent(e.address || e.venue)}" target="_blank" rel="noopener">${ICON.pin}Маршрут</a>
                <button class="btn btn-sm btn-soft" type="button" data-ics="${esc(e.id)}">${ICON.cal}В календарь</button>
              </div>
            </header>
            <div class="passes">
              ${tickets.map((t, i) => `
                <article class="pass" aria-label="Билет ${i + 1} из ${tickets.length}">
                  <div class="pass-main${photoOf(e) ? ' has-band' : ''}">
                    ${photoOf(e) ? `<div class="pass-band" aria-hidden="true"><img src="${esc(thumb(photoOf(e)))}" alt="" decoding="async"></div>` : ''}
                    <span class="cat-tag">${CATS[e.cat].name}</span>
                    <h3>Билет ${i + 1}${tickets.length > 1 ? ` из ${tickets.length}` : ''}</h3>
                    <dl class="pass-grid">
                      <div><dt>Гость</dt><dd>${esc(t.holder)}</dd></div>
                      <div><dt>Тариф</dt><dd>${esc(t.tierName)}</dd></div>
                      <div><dt>Цена</dt><dd>${money(t.price)}</dd></div>
                      <div><dt>Вход</dt><dd>с ${e.start}</dd></div>
                    </dl>
                  </div>
                  <div class="pass-stub">
                    ${qrSvg(t.code)}
                    <span class="pass-code">${esc(t.code)}</span>
                    <small>Покажите код на входе</small>
                  </div>
                </article>`).join('')}
            </div>
          </section>`;
        }).join('')}
      </div>`;

    $$('[data-ics]', main).forEach((b) => b.addEventListener('click', () => {
      downloadIcs(byId[b.dataset.ics]);
      toast('Файл для календаря скачан');
    }));
    $('#print').addEventListener('click', () => window.print());
    everyMinute(tickCountdowns);
  }

  function whenChip(e) {
    const cd = countdown(e);
    return `<span class="when-chip when-${cd.kind}" data-cd="${esc(e.id)}">${cd.text}</span>`;
  }

  function tickCountdowns() {
    $$('[data-cd]', main).forEach((chip) => {
      const e = Store.event(chip.dataset.cd);
      if (!e) return;
      const cd = countdown(e);
      chip.className = `when-chip when-${cd.kind}`;
      chip.textContent = cd.text;
    });
  }

  /* "Через 3 дня", "Сегодня в 20:00", "Идёт сейчас" */
  function countdown(e) {
    const n = nowMinutes();
    if (e.dayOffset === 0) {
      if (n < e.startMin) {
        const m = e.startMin - n;
        return { kind: 'soon', text: m < 60 ? `Через ${m} мин` : `Сегодня в ${e.start}` };
      }
      return n < e.endMin ? { kind: 'live', text: 'Идёт сейчас' } : { kind: 'past', text: 'Уже прошло' };
    }
    if (e.dayOffset === 1) return { kind: 'soon', text: `Завтра в ${e.start}` };
    if (e.dayOffset > 1) return { kind: 'later', text: `Через ${e.dayOffset} ${plural(e.dayOffset, ['день', 'дня', 'дней'])}` };
    return { kind: 'past', text: 'Уже прошло' };
  }

  /* =======================================================
     Organizer
     ======================================================= */
  function viewOrganizer() {
    const mine = Store.events().filter((e) => e.mine);
    const sold = sum(mine, (e) => sum(e.tiers, (t) => t.soldAll));
    const revenue = sum(mine, (e) => sum(e.tiers, (t) => t.soldAll * t.price));
    const ahead = mine.filter(isUpcoming).length;

    main.innerHTML = `
      <section class="wrap page-head">
        <div class="page-head-row">
          <div>
            <h1>Кабинет организатора</h1>
            <p class="lead">${esc(orgName())}: продажи и события на ближайшие недели.</p>
          </div>
          <a class="btn btn-primary" href="#/create">Создать событие</a>
        </div>
      </section>
      <section class="wrap">
        <dl class="summary">
          <div><dt>Продано билетов</dt><dd>${num(sold)}</dd></div>
          <div><dt>Выручка</dt><dd>${num(revenue)} ₸</dd></div>
          <div><dt>Событий впереди</dt><dd>${ahead}</dd></div>
        </dl>
        ${salesChart(mine)}
        <h2 class="h2 org-sub">События</h2>
        <div class="table-wrap">
          <table>
            <caption class="sr">Ваши события и продажи. Раскройте строку, чтобы увидеть тарифы.</caption>
            <thead><tr><th scope="col">Событие</th><th scope="col">Дата</th><th scope="col">Продано</th><th scope="col">Выручка</th></tr></thead>
            <tbody>
              ${mine.map((e) => {
                const s = sum(e.tiers, (t) => t.soldAll), total = sum(e.tiers, (t) => t.total);
                const pct = total ? Math.round((s / total) * 100) : 0;
                const detailId = `tiers-${esc(e.id)}`;
                return `
                  <tr style="${catStyle(e.cat)}">
                    <td>
                      <div class="td-event">
                        <button class="row-toggle" type="button" aria-expanded="false" aria-controls="${detailId}" aria-label="Тарифы: ${esc(e.title)}">
                          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>
                        </button>
                        ${photoOf(e) ? `<img class="td-thumb" src="${esc(thumb(photoOf(e)))}" alt="" loading="lazy" decoding="async">` : ''}
                        <div><a href="#/event/${esc(e.id)}">${esc(e.title)}</a><span class="cat-tag td-cat">${CATS[e.cat].name}</span></div>
                      </div>
                    </td>
                    <td class="num">${fmt.short(e.date)}, ${e.start}</td>
                    <td>
                      <div class="bar" role="img" aria-label="Продано ${pct}%"><i style="width:${pct}%"></i></div>
                      <div class="bar-text">${num(s)} из ${num(total)}, ${pct}%</div>
                    </td>
                    <td class="num">${num(sum(e.tiers, (t) => t.soldAll * t.price))} ₸</td>
                  </tr>
                  <tr class="tier-detail" id="${detailId}" hidden style="${catStyle(e.cat)}">
                    <td colspan="4">
                      <div class="tier-list">
                        ${e.tiers.map((t) => {
                          const tp = t.total ? Math.round((t.soldAll / t.total) * 100) : 0;
                          return `
                            <div class="tier-item">
                              <div class="tier-item-head"><strong>${esc(t.name)}</strong><span>${money(t.price)}</span></div>
                              <div class="bar bar-wide" role="img" aria-label="Продано ${tp}%"><i style="width:${tp}%"></i></div>
                              <div class="bar-text">${num(t.soldAll)} из ${num(t.total)}${t.left === 0 ? ', распродано' : `, осталось ${num(t.left)}`}</div>
                              <div class="tier-item-rev">${num(t.soldAll * t.price)} ₸</div>
                            </div>`;
                        }).join('')}
                      </div>
                    </td>
                  </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>
      </section>`;

    $$('.row-toggle', main).forEach((b) => b.addEventListener('click', () => {
      const open = b.getAttribute('aria-expanded') !== 'true';
      b.setAttribute('aria-expanded', open);
      document.getElementById(b.getAttribute('aria-controls')).hidden = !open;
    }));
    bindChart();
  }

  /* ---------- sales chart: tickets per day, last 14 days ---------- */
  function salesData(mine) {
    const prices = mine.flatMap((e) => e.tiers.map((t) => [t.price, t.soldAll]));
    const sold = sum(prices, ([, s]) => s) || 1;
    const avg = Math.round(sum(prices, ([p, s]) => p * s) / sold);
    const today = dates.today();
    const dayFrac = Math.min(1, nowMinutes() / 1320);
    return Array.from({ length: 14 }, (_, k) => {
      const i = k - 13; // -13 … 0
      const date = dates.addDays(today, i);
      const wd = date.getDay();
      const wave = Math.sin(k * 1.7) * 9 + Math.cos(k * 0.9) * 6; // deterministic "noise"
      let n = 34 + k * 5 + ([5, 6, 0].includes(wd) ? 30 : 0) + wave;
      if (i === 0) n *= dayFrac; // today is still in progress
      n = Math.max(0, Math.round(n));
      return { date, n, rev: n * avg, today: i === 0 };
    });
  }

  function salesChart(mine) {
    const data = salesData(mine);
    const max = Math.max(...data.map((d) => d.n));
    const top = Math.ceil(max / 50) * 50 || 50;
    const peak = data.reduce((a, d) => (d.n > a.n ? d : a), data[0]);
    const total = sum(data, (d) => d.n), totalRev = sum(data, (d) => d.rev);
    const label = (d) => (d.today ? 'Сегодня' : fmt.short(d.date));
    return `
      <figure class="chart" aria-labelledby="chart-title">
        <figcaption class="chart-head">
          <div>
            <h2 class="h2" id="chart-title">Продажи за 14 дней</h2>
            <p class="muted">Билеты в день по всем вашим событиям. Сегодняшний столбец заштрихован: день ещё не закончился.</p>
          </div>
          <dl class="chart-totals">
            <div><dt>Билетов</dt><dd>${num(total)}</dd></div>
            <div><dt>Выручка</dt><dd>${num(totalRev)} ₸</dd></div>
          </dl>
        </figcaption>
        <div class="chart-body">
          <div class="chart-grid" aria-hidden="true">
            ${[top, top / 2, 0].map((v) => `<div class="gridline" style="bottom:${(v / top) * 100}%"><span>${num(v)}</span></div>`).join('')}
          </div>
          <div class="chart-bars" role="group" aria-label="Билеты по дням. Стрелки влево и вправо переключают день">
            ${data.map((d, i) => `
              <button class="bar-col${d.today ? ' is-today' : ''}" type="button" tabindex="${d.today ? 0 : -1}" data-i="${i}"
                aria-label="${label(d)}: ${d.n} ${plural(d.n, ['билет', 'билета', 'билетов'])}, ${num(d.rev)} ₸${d.today ? ', день ещё идёт' : ''}"
                data-tip-title="${d.today ? `Сегодня, ${fmt.short(d.date)}` : fmt.long(d.date)}"
                data-tip-n="${d.n} ${plural(d.n, ['билет', 'билета', 'билетов'])}" data-tip-rev="${num(d.rev)} ₸">
                <span class="bar-v" style="height:${(d.n / top) * 100}%">
                  ${d === peak || d.today ? `<span class="bar-label">${d.n}</span>` : ''}
                </span>
              </button>`).join('')}
          </div>
          <div class="chart-tip" role="presentation" hidden></div>
        </div>
        <div class="chart-x" aria-hidden="true">
          ${data.map((d, i) => `<span>${i % 2 === 1 || d.today ? label(d) : ''}</span>`).join('')}
        </div>
        <details class="chart-table">
          <summary>Показать таблицей</summary>
          <table>
            <thead><tr><th scope="col">День</th><th scope="col">Билетов</th><th scope="col">Выручка</th></tr></thead>
            <tbody>${data.map((d) => `<tr><td>${label(d)}${d.today ? '' : `, ${fmt.wdShort(d.date)}`}</td><td class="num">${d.n}</td><td class="num">${num(d.rev)} ₸</td></tr>`).join('')}</tbody>
          </table>
        </details>
      </figure>`;
  }

  function bindChart() {
    const body = $('.chart-body', main);
    if (!body) return;
    const tip = $('.chart-tip', body);
    const show = (col) => {
      tip.innerHTML = `<strong>${col.dataset.tipTitle}</strong><span>${col.dataset.tipN}</span><span>${col.dataset.tipRev}</span>`;
      tip.hidden = false;
      const b = body.getBoundingClientRect(), c = col.getBoundingClientRect();
      const bar = $('.bar-v', col).getBoundingClientRect();
      const x = Math.min(Math.max(c.left + c.width / 2 - b.left, 70), b.width - 70);
      tip.style.left = `${x}px`;
      tip.style.top = `${Math.max(0, bar.top - b.top - 8)}px`;
      body.classList.add('has-hover');
      $$('.bar-col', body).forEach((x2) => x2.classList.toggle('is-hover', x2 === col));
    };
    const hide = () => { tip.hidden = true; body.classList.remove('has-hover'); };
    $$('.bar-col', body).forEach((col) => {
      col.addEventListener('pointerenter', () => show(col));
      col.addEventListener('focus', () => show(col));
      col.addEventListener('blur', hide);
    });
    $('.chart-bars', body).addEventListener('pointerleave', hide);
    $('.chart-bars', body).addEventListener('keydown', (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      const cols = $$('.bar-col', body);
      const i = cols.indexOf(document.activeElement) + step;
      if (cols[i]) { e.preventDefault(); cols.forEach((c) => { c.tabIndex = -1; }); cols[i].tabIndex = 0; cols[i].focus(); }
    });
  }

  /* =======================================================
     Create event
     ======================================================= */
  function viewCreate() {
    const state = {
      title: '', cat: 'music', date: dates.iso(dates.addDays(dates.today(), 7)),
      start: '19:00', end: '22:00', venue: '', address: '', desc: '',
      tiers: [{ name: 'Стандарт', price: 5000, total: 100 }],
      art: 'auto',
    };
    const saved = Store.draft();
    if (saved) {
      Object.assign(state, saved.state);
      if (!state.date || dates.offset(dates.parse(state.date)) < 0) state.date = dates.iso(dates.addDays(dates.today(), 7));
    }
    const ARTS = [['auto', 'Авто'], ['0', 'Круги'], ['1', 'Полосы'], ['2', 'Фигуры'], ['3', 'Волны']];

    const toRaw = (id) => ({
      id, cat: state.cat, mine: true, organizer: ORG,
      art: state.art === 'auto' ? undefined : +state.art,
      title: state.title.trim() || 'Название события',
      venue: state.venue.trim() || 'Место проведения',
      address: state.address.trim(),
      date: state.date || dates.iso(dates.today()),
      start: state.start || '19:00', end: state.end || '22:00',
      desc: state.desc.trim() ? state.desc.trim().split(/\n\s*\n/) : ['Описание появится здесь.'],
      tiers: state.tiers.map((t, i) => ({ id: `t${i}`, name: t.name.trim() || 'Билет', price: Math.max(0, Math.round(+t.price || 0)), total: Math.max(0, Math.round(+t.total || 0)), sold: 0 })),
    });

    main.innerHTML = `
      <section class="wrap page-head">
        <h1>Новое событие</h1>
        <p class="lead">Заполните основное, остальное можно поправить после публикации. Справа видно, как событие будет выглядеть в афише.</p>
        ${saved ? `
          <div class="draft-note" id="draft-note">
            <span>Вернули черновик от ${fmt.dateGen(new Date(saved.at))}, ${new Date(saved.at).toTimeString().slice(0, 5)}.</span>
            <button class="link-btn" type="button" id="draft-reset">Начать заново</button>
          </div>` : ''}
      </section>
      <div class="wrap create-layout">
        <form class="form-card" id="create" novalidate>
          <fieldset>
            <legend>Что и где</legend>
            <div class="field">
              <label for="f-title">Название</label>
              <input class="input" id="f-title" name="title" maxlength="90" placeholder="Например, Джаз на крыше" aria-describedby="f-title-err" value="${esc(state.title)}">
              <span class="field-error" id="f-title-err" hidden></span>
            </div>
            <span class="label" id="cat-label">Категория</span>
            <div class="cat-pick" role="radiogroup" aria-labelledby="cat-label" style="margin-top:8px">
              ${Object.entries(CATS).map(([k, c]) => `
                <label style="${catStyle(k)}"><input type="radio" name="cat" value="${k}" ${k === state.cat ? 'checked' : ''}><span class="chip"><span class="dot"></span>${c.name}</span></label>`).join('')}
            </div>
            <span class="label" id="art-label">Обложка</span>
            <div class="art-pick" role="radiogroup" aria-labelledby="art-label">
              ${ARTS.map(([v, name]) => `
                <label><input type="radio" name="art" value="${v}" ${v === state.art ? 'checked' : ''}><span class="art-opt"><span class="art-thumb" data-v="${v}" style="${catStyle(state.cat)}"></span><span class="art-name">${name}</span></span></label>`).join('')}
            </div>
            <div class="row-2 row">
              <div class="field">
                <label for="f-venue">Площадка</label>
                <input class="input" id="f-venue" name="venue" placeholder="Например, Галерея «Квадрат»" aria-describedby="f-venue-err" value="${esc(state.venue)}">
                <span class="field-error" id="f-venue-err" hidden></span>
              </div>
              <div class="field">
                <label for="f-address">Адрес</label>
                <input class="input" id="f-address" name="address" placeholder="Улица, дом" value="${esc(state.address)}">
              </div>
            </div>
          </fieldset>

          <fieldset>
            <legend>Когда</legend>
            <div class="row">
              <div class="field">
                <label for="f-date">Дата</label>
                <input class="input" id="f-date" name="date" type="date" value="${state.date}" min="${dates.iso(dates.today())}" aria-describedby="f-date-err">
                <span class="field-error" id="f-date-err" hidden></span>
              </div>
              <div class="field">
                <label for="f-start">Начало</label>
                <input class="input" id="f-start" name="start" type="time" value="${state.start}">
              </div>
              <div class="field">
                <label for="f-end">Окончание</label>
                <input class="input" id="f-end" name="end" type="time" value="${state.end}" aria-describedby="f-end-hint f-end-err">
                <span class="field-hint" id="f-end-hint">Если позже полуночи, укажите время следующего дня</span>
                <span class="field-error" id="f-end-err" hidden></span>
              </div>
            </div>
          </fieldset>

          <fieldset>
            <legend>Билеты</legend>
            <div id="tiers"></div>
            <span class="field-error" id="tiers-err" hidden></span>
            <button class="add-tier" type="button" id="add-tier">Добавить тариф</button>
          </fieldset>

          <fieldset>
            <legend>Описание</legend>
            <div class="field">
              <label for="f-desc">О событии</label>
              <textarea class="input" id="f-desc" name="desc" placeholder="Что будет, для кого и что взять с собой. Пустая строка начинает новый абзац.">${esc(state.desc)}</textarea>
            </div>
          </fieldset>

          <div class="form-actions">
            <button class="btn btn-primary btn-lg" type="submit">Опубликовать событие</button>
            <a class="btn btn-outline btn-lg" href="#/organizer">Отмена</a>
            <span class="draft-status" id="draft-status" aria-live="polite"></span>
          </div>
        </form>

        <aside class="preview" aria-label="Предпросмотр">
          <p class="preview-label">Так событие увидят в афише</p>
          <div id="pv-poster"></div>
          <div class="sort pv-switch" role="group" aria-label="Вид карточки в афише">
            <button type="button" data-pv="tickets" aria-pressed="true">Билет</button>
            <button type="button" data-pv="posters" aria-pressed="false">Афиша</button>
          </div>
          <div id="pv-card"></div>
        </aside>
      </div>`;

    const form = $('#create');
    let pvView = 'tickets';
    $$('[data-pv]', main).forEach((b) => b.addEventListener('click', () => {
      pvView = b.dataset.pv;
      $$('[data-pv]', main).forEach((x) => x.setAttribute('aria-pressed', x === b));
      renderPreview();
    }));

    // Autosave: an unfinished event survives a closed tab. Saved only once there is something to keep.
    let draftTimer;
    function saveDraftSoon() {
      clearTimeout(draftTimer);
      draftTimer = setTimeout(() => {
        const worth = state.title.trim() || state.venue.trim() || state.address.trim() || state.desc.trim();
        if (!worth) { Store.clearDraft(); $('#draft-status').textContent = ''; return; }
        Store.saveDraft({ at: Date.now(), state });
        $('#draft-status').textContent = 'Черновик сохранён';
      }, 500);
    }
    addCleanup(() => clearTimeout(draftTimer));
    const reset = $('#draft-reset');
    if (reset) reset.addEventListener('click', () => {
      Store.clearDraft();
      runCleanups();
      viewCreate();
      $('#f-title').focus();
    });

    function renderTiers() {
      $('#tiers').innerHTML = state.tiers.map((t, i) => `
        <div class="tier-row" data-i="${i}">
          <div class="field"><label for="t-name-${i}">Тариф</label><input class="input" id="t-name-${i}" data-k="name" value="${esc(t.name)}" placeholder="Например, Танцпол"></div>
          <div class="field"><label for="t-price-${i}">Цена, ₸</label><input class="input" id="t-price-${i}" data-k="price" type="number" min="0" step="500" value="${t.price}"></div>
          <div class="field"><label for="t-total-${i}">Мест</label><input class="input" id="t-total-${i}" data-k="total" type="number" min="1" value="${t.total}"></div>
          <button class="icon-btn" type="button" data-remove="${i}" aria-label="Удалить тариф ${i + 1}" ${state.tiers.length === 1 ? 'disabled' : ''}>${ICON.trash}</button>
        </div>`).join('');
    }

    function renderThumbs() {
      $$('.art-thumb', form).forEach((t) => {
        const v = t.dataset.v;
        t.innerHTML = posterArt({ cat: state.cat, title: state.title.trim() || 'Название события', art: v === 'auto' ? undefined : +v });
      });
    }

    function renderPreview() {
      const ev = Store.hydrate(toRaw('preview'));
      $('#pv-poster').innerHTML = poster(ev, 'p');
      $('#pv-card').innerHTML = pvView === 'posters' ? posterCard(ev, { static: true }) : ticketCard(ev, { static: true });
      const h = $('#pv-poster .poster-content p');
      h.style.cssText = 'font-family:var(--display);font-weight:700;font-size:24px;line-height:1.05;letter-spacing:-0.02em';
    }

    form.addEventListener('input', (e) => {
      const el = e.target;
      const row = el.closest('.tier-row');
      if (row) state.tiers[+row.dataset.i][el.dataset.k] = el.value;
      else if (el.name in state) state[el.name] = el.value;
      if (el.name === 'title' || el.name === 'cat') renderThumbs();
      renderPreview();
      saveDraftSoon();
    });
    $('#tiers').addEventListener('click', (e) => {
      const b = e.target.closest('[data-remove]');
      if (!b) return;
      state.tiers.splice(+b.dataset.remove, 1);
      renderTiers(); renderPreview(); saveDraftSoon();
      $('#add-tier').focus();
    });
    $('#add-tier').addEventListener('click', () => {
      state.tiers.push({ name: '', price: 0, total: 50 });
      renderTiers(); renderPreview(); saveDraftSoon();
      $(`#t-name-${state.tiers.length - 1}`).focus();
    });

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const checks = [
        ['f-title', !state.title.trim() ? 'Укажите название события' : ''],
        ['f-venue', !state.venue.trim() ? 'Укажите площадку' : ''],
        ['f-date', !state.date ? 'Выберите дату' : dates.offset(dates.parse(state.date)) < 0 ? 'Дата уже прошла, выберите сегодняшнюю или будущую' : ''],
        ['f-end', state.start === state.end ? 'Окончание должно отличаться от начала' : ''],
      ];
      let firstBad = null;
      checks.forEach(([id, msg]) => {
        const input = $(`#${id}`), err = $(`#${id}-err`);
        err.textContent = msg; err.hidden = !msg;
        input.setAttribute('aria-invalid', !!msg);
        if (msg && !firstBad) firstBad = input;
      });
      const badTier = state.tiers.findIndex((t) => !t.name.trim() || !(+t.total > 0) || +t.price < 0);
      const tErr = $('#tiers-err');
      tErr.hidden = badTier === -1;
      tErr.textContent = badTier === -1 ? '' : `Проверьте тариф ${badTier + 1}: нужно название и хотя бы одно место`;
      if (badTier !== -1 && !firstBad) firstBad = $(`#t-name-${badTier}`);
      if (firstBad) { firstBad.focus(); return; }

      if (!(await Store.requireAuth('Войдите, чтобы опубликовать событие. Черновик сохранится.'))) return;
      const who = Store.user ? Store.user() : null;
      if (who && who.role === 'visitor') {
        toast('Публиковать события могут организаторы. Выйдите и зарегистрируйтесь с отметкой «Я организатор».');
        return;
      }
      const submit = form.querySelector('[type="submit"]');
      if (submit) submit.disabled = true;
      const id = `c${Date.now().toString(36)}`;
      let created;
      try {
        created = await Store.addEvent(toRaw(id));
      } catch (err) {
        if (submit) submit.disabled = false;
        if (err.authLost) { form.requestSubmit(); return; } // asks to sign in again; the draft is kept
        toast(err.message || 'Не удалось опубликовать событие');
        return;
      }
      clearTimeout(draftTimer);
      Store.clearDraft();
      toast('Событие опубликовано');
      location.hash = `#/event/${(created && created.id) || id}`;
    });

    renderTiers();
    renderThumbs();
    renderPreview();
  }

  /* =======================================================
     404 and router
     ======================================================= */
  function viewNotFound() {
    document.title = 'Страница не найдена — EventFlow';
    main.innerHTML = `
      <section class="wrap page-head">
        <div class="nf" style="${catStyle('art')}">
          <svg class="nf-art" viewBox="0 0 260 150" aria-hidden="true">
            <g transform="rotate(-12 70 80)">
              <path d="M20 40h88v22a12 12 0 0 0 0 24v22H20a8 8 0 0 1-8-8V48a8 8 0 0 1 8-8z" fill="var(--soft)" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round"/>
              <path d="M108 40l-6 9 6 9-6 9 6 9-6 9 6 9-6 6" fill="none" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round"/>
              <circle cx="46" cy="74" r="10" fill="var(--c)"/>
            </g>
            <g transform="rotate(14 190 80)">
              <path d="M150 40h88a8 8 0 0 1 8 8v52a8 8 0 0 1-8 8h-88V86a12 12 0 0 0 0-24z" fill="var(--soft)" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round"/>
              <path d="M150 40l6 9-6 9 6 9-6 9 6 9-6 9 6 6" fill="none" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round"/>
              <path d="M178 64h48M178 80h30" stroke="var(--ink)" stroke-width="2.5" stroke-linecap="round" opacity=".45"/>
            </g>
          </svg>
          <h1>Такой страницы нет</h1>
          <p class="lead">Возможно, событие удалили или ссылка устарела. Загляните в афишу, там много другого.</p>
          <p class="nf-actions"><a class="btn btn-primary" href="#/events">Открыть афишу</a><a class="btn btn-outline" href="#/">На главную</a></p>
        </div>
      </section>`;
  }

  function updateBadge() {
    const n = Store.tickets().length;
    $$('[data-ticket-count]').forEach((b) => { b.hidden = n === 0; b.textContent = n; });
  }

  function markNav(nav) {
    $$('[data-nav]').forEach((a) => {
      if (a.dataset.nav === nav) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
  }

  const TITLES = {
    '': 'EventFlow — события Алматы',
    events: 'Афиша — EventFlow',
    tickets: 'Мои билеты — EventFlow',
    organizer: 'Кабинет организатора — EventFlow',
    create: 'Новое событие — EventFlow',
  };

  function router() {
    const raw = location.hash.replace(/^#/, '') || '/';
    const [path, query] = raw.split('?');
    const parts = path.split('/').filter(Boolean);
    const section = parts[0] || '';
    document.title = TITLES[section] || TITLES[''];

    const favsView = section === 'events' && new URLSearchParams(query || '').get('favs') === '1';
    markNav(favsView ? 'favs' : { event: 'events', create: 'organizer' }[section] || section);

    const render = () => {
      runCleanups();
      switch (section) {
        case '': viewHome(); break;
        case 'events': viewEvents(new URLSearchParams(query || '')); break;
        case 'event': viewEvent(decodeURIComponent(parts[1] || '')); break;
        case 'tickets': viewTickets(); break;
        case 'organizer': viewOrganizer(); break;
        case 'create': viewCreate(); break;
        default: viewNotFound();
      }
      updateBadge();
      window.scrollTo({ top: 0, behavior: 'instant' });
      main.focus({ preventScroll: true });
    };

    // Cross-fade between pages; the clicked card morphs into the event poster.
    const canAnimate = firstRenderDone && document.startViewTransition
      && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    firstRenderDone = true;
    if (canAnimate) {
      // A newer navigation may interrupt this one; the page still renders, so the rejection is expected.
      const t = document.startViewTransition(render);
      t.ready.catch(() => {});
      t.finished.catch(() => {});
      t.updateCallbackDone.catch(() => {});
    } else render();
  }
  let firstRenderDone = false;

  // Tag the card that was clicked, so the transition knows what to morph.
  document.addEventListener('click', (e) => {
    const card = e.target.closest('a.tcard, a.pcard, a.feature, a.cap');
    if (!card || e.defaultPrevented) return;
    // Only one element may carry the name at a time (e.g. a "similar" card under a poster).
    $$('.poster').forEach((p) => { p.style.viewTransitionName = ''; });
    card.style.viewTransitionName = 'ev-poster';
  });

  /* ---------- favourites: one handler for every heart on the page ---------- */
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-fav]');
    if (!btn) return;
    const id = btn.dataset.fav;
    const on = Store.toggleFav(id);
    applyFav(id, on, true);
    if (on) toast('Добавлено в избранное');
    else toast('Убрано из избранного', {
      label: 'Вернуть',
      onClick: () => { if (!Store.isFav(id)) applyFav(id, Store.toggleFav(id), false); },
    });
  });

  function applyFav(id, on, fromClick) {
    const ev = Store.event(id);
    $$('[data-fav]').filter((b) => b.dataset.fav === id).forEach((b) => {
      b.setAttribute('aria-pressed', on);
      if (b.classList.contains('fav')) {
        b.setAttribute('aria-label', `${on ? 'Убрать из избранного' : 'В избранное'}: ${ev ? ev.title : ''}`);
        b.title = on ? 'Убрать из избранного' : 'В избранное';
      }
      const t = $('.fav-text', b);
      if (t) t.textContent = on ? 'В избранном' : 'В избранное';
      b.classList.remove('pop');
      if (on) { void b.offsetWidth; b.classList.add('pop'); }
    });
    // On the afisha, keep the counter and a favourites-only list in step.
    if ($('#fav-n')) {
      if (filt.favs) {
        renderResults();
        if (fromClick) $('#favs').focus(); // the clicked card may be gone
      } else $('#fav-n').textContent = Store.favs().length;
    }
  }

  /* ---------- quick search ("/" or Ctrl+K) ---------- */
  function openSearch() {
    if ($('.modal-backdrop')) return;
    const events = Store.events().filter(isUpcoming);
    let items = [], active = 0;

    const m = openModal(`
      <h2 id="m-title" class="sr">Поиск по событиям</h2>
      <div class="cmd-input">
        ${ICON.search}
        <input id="cmd-q" type="text" autocomplete="off" placeholder="Событие, площадка или категория"
          role="combobox" aria-expanded="true" aria-controls="cmd-list" aria-autocomplete="list">
        <button class="cmd-close" type="button" data-close>Закрыть</button>
      </div>
      <p class="cmd-label" id="cmd-label"></p>
      <ul class="cmd-list" id="cmd-list" role="listbox" aria-labelledby="cmd-label"></ul>
      <p class="cmd-hint">Стрелки выбирают, Enter открывает, Esc закрывает</p>`, { className: 'is-cmd' });

    const input = $('#cmd-q', m.box), list = $('#cmd-list', m.box), lbl = $('#cmd-label', m.box);

    function setActive(i) {
      active = Math.max(0, Math.min(items.length - 1, i));
      $$('[role="option"]', list).forEach((li, k) => li.setAttribute('aria-selected', k === active));
      const cur = $(`#cmd-${active}`, list);
      if (cur) { input.setAttribute('aria-activedescendant', cur.id); cur.scrollIntoView({ block: 'nearest' }); }
    }
    function render() {
      const q = input.value.trim().toLowerCase();
      items = q
        ? events.filter((e) => `${e.title} ${e.venue} ${e.organizer} ${CATS[e.cat].name}`.toLowerCase().includes(q)).slice(0, 8)
        : events.slice(0, 6);
      lbl.textContent = q ? (items.length ? 'Найдено' : '') : 'Ближайшие события';
      list.innerHTML = items.length
        ? items.map((e, i) => `
            <li role="option" id="cmd-${i}" aria-selected="false" style="${catStyle(e.cat)}">
              <a href="#/event/${esc(e.id)}" tabindex="-1" data-close>
                <span class="cmd-dot${photoOf(e) ? ' has-photo' : ''}" aria-hidden="true">${photoOf(e) ? `<img src="${esc(thumb(photoOf(e)))}" alt="" loading="lazy" decoding="async">` : ''}</span>
                <span class="cmd-text"><strong>${esc(e.title)}</strong><span>${fmt.whenShort(e)}, ${esc(e.venue)}</span></span>
                <span class="cmd-price">${priceFrom(e)}</span>
              </a>
            </li>`).join('')
        : `<li class="cmd-empty">По запросу «${esc(input.value.trim())}» ничего нет. Попробуйте другое слово или <a href="#/events" data-close>откройте всю афишу</a>.</li>`;
      input.removeAttribute('aria-activedescendant');
      if (items.length) setActive(0);
    }

    input.addEventListener('input', render);
    input.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
      else if (e.key === 'Enter' && items[active]) {
        e.preventDefault();
        const href = `#/event/${items[active].id}`;
        m.close();
        location.hash = href;
      }
    });
    list.addEventListener('pointermove', (e) => {
      const li = e.target.closest('[role="option"]');
      if (li) setActive(+li.id.split('-')[1]);
    });
    render();
  }

  $('#search-open').addEventListener('click', openSearch);
  document.addEventListener('keydown', (e) => {
    const typing = e.target.closest && e.target.closest('input, textarea, select, [contenteditable="true"]');
    if ((e.key === '/' && !typing && !e.ctrlKey && !e.metaKey) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) {
      e.preventDefault();
      openSearch();
    }
  });

  /* ---------- theme ---------- */
  const themeBtn = $('#theme-toggle');
  const themeMeta = $('meta[name="theme-color"]');
  const isDark = () => document.documentElement.getAttribute('data-theme') === 'dark';
  function applyTheme(dark, animate) {
    const root = document.documentElement;
    if (animate) {
      root.classList.add('theme-anim');
      setTimeout(() => root.classList.remove('theme-anim'), 350);
    }
    if (dark) root.setAttribute('data-theme', 'dark');
    else root.removeAttribute('data-theme');
    themeMeta.setAttribute('content', dark ? '#100F2B' : '#F3F4F9');
    themeBtn.setAttribute('aria-label', dark ? 'Включить светлую тему' : 'Включить тёмную тему');
  }
  themeBtn.addEventListener('click', () => {
    const dark = !isDark();
    try { localStorage.setItem('ef_theme', dark ? 'dark' : 'light'); } catch (e) { /* private mode */ }
    applyTheme(dark, true);
  });
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
    if (!localStorage.getItem('ef_theme')) applyTheme(e.matches, true);
  });
  applyTheme(isDark(), false);

  // With the backend, wait for events and the session before the first render.
  (Store.ready || Promise.resolve()).finally(() => {
    window.addEventListener('hashchange', router);
    router();
  });
})();
