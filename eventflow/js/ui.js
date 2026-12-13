/* EventFlow — shared UI helpers and components. */
(function () {
  const { CATS, PHOTOS, dates } = window.EF;

  const MON_SHORT = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];
  const MON_GEN = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
  const WD_SHORT = ['вс', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб'];
  const WD_FULL = ['воскресенье', 'понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота'];
  const WD_IN = ['в воскресенье', 'в понедельник', 'во вторник', 'в среду', 'в четверг', 'в пятницу', 'в субботу'];

  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));

  function plural(n, forms) {
    const a = Math.abs(n) % 100, b = a % 10;
    if (a > 10 && a < 20) return forms[2];
    if (b > 1 && b < 5) return forms[1];
    if (b === 1) return forms[0];
    return forms[2];
  }

  const num = (n) => new Intl.NumberFormat('ru-RU').format(n);
  const money = (n) => (n === 0 ? 'Бесплатно' : `${num(n)} ₸`);

  function priceFrom(ev) {
    const prices = ev.tiers.map((t) => t.price);
    const min = Math.min(...prices), max = Math.max(...prices);
    if (max === 0) return 'Бесплатно';
    if (min === max) return money(min);
    return `от ${num(min)} ₸`;
  }

  const fmt = {
    short: (d) => `${d.getDate()} ${MON_SHORT[d.getMonth()]}`,
    long: (d) => `${d.getDate()} ${MON_GEN[d.getMonth()]}, ${WD_FULL[d.getDay()]}`,
    monthGen: (d) => MON_GEN[d.getMonth()],
    wdShort: (d) => WD_SHORT[d.getDay()],
    dateGen: (d) => `${d.getDate()} ${MON_GEN[d.getMonth()]}`,
    dayName(d) {
      const o = dates.offset(d);
      if (o === 0) return 'Сегодня';
      if (o === 1) return 'Завтра';
      const w = WD_FULL[d.getDay()];
      return w[0].toUpperCase() + w.slice(1);
    },
    dayLabel(d) {
      const o = dates.offset(d);
      if (o === 0) return 'Сегодня';
      if (o === 1) return 'Завтра';
      const w = WD_SHORT[d.getDay()];
      return `${w[0].toUpperCase()}${w.slice(1)}, ${d.getDate()}`;
    },
    dayIn(d) {
      const o = dates.offset(d);
      if (o === 0) return 'сегодня';
      if (o === 1) return 'завтра';
      return WD_IN[d.getDay()];
    },
    whenShort(ev) {
      const o = ev.dayOffset;
      const day = o === 0 ? 'Сегодня' : o === 1 ? 'Завтра' : fmt.short(ev.date);
      return `${day}, ${ev.start}`;
    },
  };

  const catStyle = (cat) => `--c:${CATS[cat].color};--soft:${CATS[cat].soft}`;

  /* ---------- seeded randomness for generated art ---------- */
  function hash(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function rng(seed) {
    return function () {
      seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* ---------- components ---------- */
  function ticketCard(ev, opts = {}) {
    const d = ev.date;
    const free = ev.tiers.every((t) => t.price === 0);
    const tag = opts.static ? 'div' : 'a';
    const href = opts.static ? '' : ` href="#/event/${esc(ev.id)}"`;
    const card = `
      <${tag} class="tcard"${href} style="${catStyle(ev.cat)}">
        <div class="tcard-stub" aria-hidden="true">
          <span class="tcard-day">${d.getDate()}</span>
          <span class="tcard-mon">${MON_SHORT[d.getMonth()]}</span>
          <span class="tcard-wd">${WD_SHORT[d.getDay()]}</span>
        </div>
        <div class="tcard-body">
          <span class="cat-tag">${CATS[ev.cat].name}</span>
          <h3>${esc(ev.title)}</h3>
          <p class="tcard-where">${esc(ev.venue)}</p>
          <div class="tcard-foot">
            <span><span class="sr">${fmt.long(d)}, </span>${fmt.whenShort(ev)}</span>
            <span class="${free ? 'price-free' : ''}">${priceFrom(ev)}</span>
          </div>
        </div>
      </${tag}>`;
    // The heart sits beside the link, not inside it: a button nested in <a> is invalid.
    return opts.static ? card : `<div class="tcard-wrap">${card}${favButton(ev)}</div>`;
  }

  const HEART = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5s-7.5-4.6-9.3-9.2C1.4 8 3.5 4.5 7 4.5c2.1 0 3.6 1.1 5 2.9 1.4-1.8 2.9-2.9 5-2.9 3.5 0 5.6 3.5 4.3 6.8-1.8 4.6-9.3 9.2-9.3 9.2z"/></svg>';

  function favButton(ev, withText = false) {
    const on = EF.Store.isFav(ev.id);
    const label = `${on ? 'Убрать из избранного' : 'В избранное'}: ${ev.title}`;
    return withText
      ? `<button class="btn btn-sm btn-soft fav-btn" type="button" data-fav="${esc(ev.id)}" aria-pressed="${on}">${HEART}<span class="fav-text">${on ? 'В избранном' : 'В избранное'}</span></button>`
      : `<button class="fav" type="button" data-fav="${esc(ev.id)}" aria-pressed="${on}" aria-label="${esc(label)}" title="${on ? 'Убрать из избранного' : 'В избранное'}">${HEART}</button>`;
  }

  /* The event's own photo, else its category photo, else nothing. */
  const photoOf = (ev) => ev.photo || PHOTOS[ev.cat] || '';
  /* A 480px copy for small spots (thumbnails, tiles); the full photo stays for posters. */
  const thumb = (src) => (src ? src.replace(/^img\//, 'img/thumb/') : '');

  /* A generated poster: the category colour plus one of four geometric compositions. */
  function posterArt(ev) {
    const c = CATS[ev.cat];
    const r = rng(hash(`${ev.cat}|${ev.title}`));
    const auto = Math.floor(r() * 4);
    // "Auto" means the category photo when there is one; a picked pattern always wins.
    if (!Number.isInteger(ev.art) && photoOf(ev)) {
      return `<img class="art-photo" src="${esc(photoOf(ev))}" alt="" decoding="async" onload="this.classList.add('is-loaded')">`;
    }
    const v = Number.isInteger(ev.art) ? ev.art : auto; // organizer may pick a cover
    let s = '';
    if (v === 0) {
      const cx = 560 + r() * 220, cy = 40 + r() * 140;
      for (let i = 9; i >= 1; i--) {
        s += `<circle cx="${cx}" cy="${cy}" r="${i * 62}" fill="none" stroke="#fff" stroke-opacity="${(0.05 + i * 0.018).toFixed(3)}" stroke-width="20"/>`;
      }
    } else if (v === 1) {
      const angle = -18 - r() * 22;
      for (let i = -6; i < 16; i++) {
        const w = 18 + Math.floor(r() * 46);
        s += `<rect x="${i * 74}" y="-300" width="${w}" height="1200" fill="#fff" fill-opacity="${(0.08 + r() * 0.16).toFixed(3)}" transform="rotate(${angle.toFixed(1)} 400 250)"/>`;
      }
    } else if (v === 2) {
      const x = 470 + r() * 160;
      s += `<circle cx="${x}" cy="210" r="190" fill="#fff" fill-opacity=".2"/>`;
      s += `<path d="M${x + 60} 500 a170 170 0 0 1 340 0 z" fill="#16163A" fill-opacity=".22"/>`;
      s += `<rect x="${x - 330}" y="${40 + r() * 60}" width="150" height="150" rx="6" fill="#fff" fill-opacity=".16" transform="rotate(${(r() * 30 - 15).toFixed(1)} ${x - 255} 150)"/>`;
      s += `<circle cx="${x + 230}" cy="90" r="34" fill="#FFC23D"/>`;
    } else {
      const amp = 26 + r() * 26;
      for (let i = 0; i < 9; i++) {
        const y = 40 + i * 52;
        s += `<path d="M-20 ${y} C 150 ${y - amp}, 250 ${y + amp}, 400 ${y} S 650 ${y - amp}, 820 ${y}" fill="none" stroke="#fff" stroke-opacity="${(0.08 + i * 0.03).toFixed(3)}" stroke-width="14" stroke-linecap="round"/>`;
      }
    }
    return `<svg viewBox="0 0 800 500" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="800" height="500" fill="${c.color}"/>${s}</svg>`;
  }

  function poster(ev, headingTag = 'h1', badge = '') {
    return `
      <header class="poster" style="${catStyle(ev.cat)}">
        ${posterArt(ev)}
        <div class="poster-date" aria-hidden="true">
          <span class="pd-day">${ev.date.getDate()}</span>
          <span>${MON_GEN[ev.date.getMonth()]}</span>
          <span class="pd-time">${ev.start}</span>
        </div>
        <div class="poster-content">
          <div class="poster-tags"><span class="cat-tag">${CATS[ev.cat].name}</span>${badge}</div>
          <${headingTag}>${esc(ev.title)}</${headingTag}>
        </div>
      </header>`;
  }

  /* A photo-first card for browsing the afisha visually. Same link and heart as the ticket card. */
  function posterCard(ev, opts = {}) {
    const tag = opts.static ? 'div' : 'a';
    const href = opts.static ? '' : ` href="#/event/${esc(ev.id)}"`;
    const d = ev.date;
    const free = ev.tiers.every((t) => t.price === 0);
    const src = Number.isInteger(ev.art) ? '' : photoOf(ev);
    const media = src
      ? `<img src="${esc(thumb(src))}" srcset="${esc(thumb(src))} 480w, ${esc(src)} 1600w" sizes="(max-width: 720px) 92vw, 400px" alt="" loading="lazy" decoding="async" onload="this.classList.add('is-loaded')">`
      : posterArt(ev);
    return `
      <div class="tcard-wrap pcard-wrap">
        <${tag} class="pcard"${href} style="${catStyle(ev.cat)}">
          <span class="pcard-media">
            ${media}
            <span class="pcard-date" aria-hidden="true"><b>${d.getDate()}</b>${MON_SHORT[d.getMonth()]}</span>
          </span>
          <span class="pcard-body">
            <span class="cat-tag">${CATS[ev.cat].name}</span>
            <h3>${esc(ev.title)}</h3>
            <span class="pcard-where">${esc(ev.venue)}</span>
            <span class="pcard-foot">
              <span><span class="sr">${fmt.long(d)}, </span>${fmt.whenShort(ev)}</span>
              <span class="${free ? 'price-free' : ''}">${priceFrom(ev)}</span>
            </span>
          </span>
        </${tag}>
        ${opts.static ? '' : favButton(ev)}
      </div>`;
  }

  /* A schematic city map around the venue: Almaty's street grid, a river, the mountains to the south.
     Seeded by the venue, so the same place always gets the same map. Not a real map. */
  function venueMap(ev) {
    const r = rng(hash(ev.venue || ev.title));
    const W = 640, H = 240, cx = 320, cy = 104;
    let blocks = '';
    const parkCol = 1 + Math.floor(r() * 7), parkRow = Math.floor(r() * 2);
    let x = -120;
    for (let c = 0; x < W + 120; c++) {
      const bw = 54 + Math.floor(r() * 14);
      let y = -60;
      for (let row = 0; y < H + 40; row++) {
        const bh = 34 + Math.floor(r() * 8);
        const nearPin = Math.abs(x + bw / 2 - cx) < bw && Math.abs(y + bh / 2 - cy) < bh;
        const park = !nearPin && (c === parkCol + 2) && (row === parkRow + 2 || row === parkRow + 3);
        blocks += `<rect class="${park ? 'm-park' : 'm-block'}" x="${x}" y="${y}" width="${bw}" height="${bh}" rx="3"/>`;
        y += bh + 9;
      }
      x += bw + (c % 4 === 3 ? 18 : 9); // every fourth street is a wide avenue
    }
    // A river runs north-south, kept clear of the pin.
    const rx = r() < 0.5 ? 90 + r() * 110 : 450 + r() * 110;
    const river = `<path class="m-water" d="M${rx} -10 C ${rx + 40} 50, ${rx - 40} 110, ${rx + 10} 170 S ${rx + 30} 230, ${rx} 260"/>`;
    // Mountains along the bottom edge: south, as everywhere in Almaty.
    let ridge = `M0 ${H}`, snow = '';
    for (let px = 0; px <= W; px += 80) {
      const peak = 176 + r() * 22, tx = px + 40;
      ridge += ` L${px} ${206 + r() * 10} L${tx} ${peak}`;
      snow += `<path class="m-snow" d="M${tx - 11} ${peak + 9} L${tx} ${peak} L${tx + 11} ${peak + 9} L${tx + 4} ${peak + 6} L${tx} ${peak + 10} L${tx - 4} ${peak + 6}z"/>`;
    }
    ridge += ` L${W} ${H} Z`;
    return `
      <svg class="venue-map" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Схема района вокруг площадки ${esc(ev.venue)}">
        <rect class="m-road" width="${W}" height="${H}"/>
        <g transform="rotate(-9 ${cx} ${cy})">${blocks}</g>
        ${river}
        <path class="m-mtn" d="${ridge}"/>${snow}
        <g class="m-compass" transform="translate(${W - 34} 32)">
          <circle r="16"/><path d="M0 -10 L5 3 L0 0 L-5 3z"/><text y="30" text-anchor="middle">С</text>
        </g>
        <circle class="m-halo" cx="${cx}" cy="${cy + 14}" r="22"/>
        <path class="m-pin" d="M${cx} ${cy + 16} c-10-12 -16-19 -16-27 a16 16 0 1 1 32 0 c0 8 -6 15 -16 27z"/>
        <circle cx="${cx}" cy="${cy - 11}" r="5.5" fill="#fff"/>
      </svg>`;
  }

  /* A decorative QR-like code (not scannable yet; the backend will issue real ones). */
  function qrSvg(seed) {
    const n = 25, r = rng(hash(seed));
    const inFinder = (x, y) => (x < 8 && y < 8) || (x >= n - 8 && y < 8) || (x < 8 && y >= n - 8);
    let d = '';
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        if (!inFinder(x, y) && r() < 0.48) d += `M${x + 2} ${y + 2}h1v1h-1z`;
      }
    }
    const finder = (x, y) =>
      `<rect x="${x + 2.5}" y="${y + 2.5}" width="6" height="6" fill="none" stroke="#16163A" stroke-width="1"/>` +
      `<rect x="${x + 4}" y="${y + 4}" width="3" height="3" fill="#16163A"/>`;
    return `<svg viewBox="0 0 ${n + 4} ${n + 4}" role="img" aria-label="QR-код билета ${esc(seed)}" shape-rendering="crispEdges">
      <rect width="${n + 4}" height="${n + 4}" fill="#fff"/>
      <path d="${d}" fill="#16163A"/>
      ${finder(0, 0)}${finder(n - 7, 0)}${finder(0, n - 7)}
    </svg>`;
  }

  /* ---------- toast ---------- */
  let toastTimer;
  /* action: optional { label, onClick }, e.g. an undo. */
  function toast(msg, action) {
    const el = document.getElementById('toast');
    el.textContent = '';
    const text = document.createElement('span');
    text.textContent = msg;
    el.append(text);
    if (action) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'toast-act';
      b.textContent = action.label;
      b.addEventListener('click', () => { el.classList.remove('show'); action.onClick(); });
      el.append(b);
    }
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), action ? 5000 : 2800);
  }

  /* ---------- modal ---------- */
  const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select, textarea';

  function openModal(html, { onClose, className = '' } = {}) {
    const prev = document.activeElement;
    const root = document.getElementById('modal-root');
    root.innerHTML = `
      <div class="modal-backdrop ${className}">
        <div class="modal" role="dialog" aria-modal="true" aria-labelledby="m-title">
          <button class="modal-close" type="button" aria-label="Закрыть" data-close>×</button>
          <div class="modal-body">${html}</div>
        </div>
      </div>`;
    const backdrop = root.firstElementChild;
    const box = backdrop.querySelector('.modal');
    document.body.style.overflow = 'hidden';

    function focusFirst() {
      const target = box.querySelector('.modal-body input, .modal-body a[href], .modal-body button') || box;
      target.focus();
    }
    function onKey(e) {
      if (e.key === 'Escape') { close(); return; }
      if (e.key !== 'Tab') return;
      const items = Array.from(box.querySelectorAll(FOCUSABLE));
      const first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
    function close() {
      if (!root.contains(backdrop)) return;
      root.innerHTML = '';
      document.body.style.overflow = '';
      document.removeEventListener('keydown', onKey);
      if (prev && document.contains(prev)) prev.focus();
      if (onClose) onClose();
    }

    backdrop.addEventListener('click', (e) => {
      if (e.target === backdrop || e.target.closest('[data-close]')) close();
    });
    document.addEventListener('keydown', onKey);
    setTimeout(focusFirst, 30);

    return {
      box,
      close,
      set(newHtml) { box.querySelector('.modal-body').innerHTML = newHtml; focusFirst(); },
    };
  }

  window.UI = { esc, plural, num, money, priceFrom, fmt, catStyle, ticketCard, posterCard, favButton, HEART, posterArt, poster, photoOf, thumb, venueMap, qrSvg, toast, openModal };
})();
