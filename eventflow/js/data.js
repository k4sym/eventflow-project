/* EventFlow — demo data and the local store. js/api.js switches it to the server when one is present. */
(function () {
  const CATS = {
    music: { name: 'Музыка', color: '#6C4DF5', soft: '#D9D0FF', lead: 'Концерты, джаз, электроника и камерные вечера.' },
    talks: { name: 'Лекции', color: '#00A389', soft: '#B8F0E0', lead: 'Открытые лекции, книжные клубы и научпоп.' },
    art:   { name: 'Искусство', color: '#F2416B', soft: '#FFC9D5', lead: 'Выставки, мастер-классы и кино под открытым небом.' },
    sport: { name: 'Спорт', color: '#FF7A1A', soft: '#FFD6B5', lead: 'Забеги, турниры и тренировки на свежем воздухе.' },
    food:  { name: 'Еда', color: '#E2A800', soft: '#FFE9A6', lead: 'Ужины от шефов, фестивали и гастровечера.' },
    tech:  { name: 'IT', color: '#1C8FE8', soft: '#C2E3FF', lead: 'Митапы, хакатоны и конференции.' },
  };

  /* The demo organizer account that "owns" some events. */
  const ORG = 'Студия «Степь»';

  /* day: offset from today, so the demo always has fresh events. */
  const BASE = [
    {
      id: 'e1', cat: 'music', day: 0, start: '20:00', end: '23:00',
      title: 'Джаз на крыше: квартет «Тянь-Шань»',
      venue: 'Терраса «Жёлтый дом»', address: 'ул. Панфилова, 110, 5 этаж',
      organizer: 'Jazz Almaty Club',
      tiers: [
        { id: 'a', name: 'Стоячие места', price: 5000, total: 120, sold: 87 },
        { id: 'b', name: 'Столик на двоих', price: 14000, total: 20, sold: 17 },
      ],
      desc: [
        'Квартет «Тянь-Шань» играет стандарты и собственные пьесы, в которых свинг встречается с мотивами казахской народной музыки.',
        'Начинаем на закате, пока над городом ещё видны горы. Бар работает весь вечер, столики у края террасы лучше бронировать заранее.',
      ],
    },
    {
      id: 'e2', cat: 'talks', day: 0, start: '18:30', end: '20:00',
      title: 'Как устроен город: открытая лекция об урбанистике',
      venue: 'Библиотека-лофт «Абай»', address: 'пр. Абая, 14',
      organizer: 'Городская лаборатория',
      tiers: [{ id: 'a', name: 'Вход по регистрации', price: 0, total: 80, sold: 61 }],
      desc: [
        'Почему одни улицы живые, а по другим никто не гуляет? Разбираем на примерах Алматы, как планировка влияет на то, где мы проводим время.',
        'После лекции полчаса вопросов и обсуждения. Вход свободный, но число мест ограничено залом.',
      ],
    },
    {
      id: 'e3', cat: 'art', day: 0, start: '19:00', end: '23:30',
      title: 'Ночь в галерее: новая казахстанская графика',
      venue: 'Галерея «Квадрат»', address: 'ул. Жибек Жолы, 64',
      organizer: 'Галерея «Квадрат»',
      tiers: [{ id: 'a', name: 'Входной билет', price: 3000, total: 200, sold: 94 }],
      desc: [
        'Двадцать молодых художников, офорт, линогравюра и цифровая графика. Авторы весь вечер в зале и рассказывают о своих работах.',
        'В 21:00 короткая экскурсия с куратором. Часть работ можно купить прямо на выставке.',
      ],
    },
    {
      id: 'e4', cat: 'sport', day: 0, start: '19:30', end: '21:00',
      title: 'Вечерний забег 5 км по набережной',
      venue: 'Набережная Есентай', address: 'Старт у пешеходного моста на Аль-Фараби',
      organizer: 'Run Club Almaty',
      tiers: [{ id: 'a', name: 'Участник', price: 0, total: 300, sold: 212 }],
      desc: [
        'Спокойный темп, три группы по скорости и пейсмейкеры в каждой. Подходит тем, кто бегает впервые.',
        'Камера хранения и вода на финише. После забега растяжка с тренером клуба.',
      ],
    },
    {
      id: 'e5', cat: 'food', day: 0, start: '20:30', end: '23:00',
      title: 'Ужин от шефа: кухня Великого шёлкового пути',
      venue: 'Ресторан «Караван»', address: 'ул. Кунаева, 32',
      organizer: 'Гастроклуб «Дастархан»',
      tiers: [{ id: 'a', name: 'Сет из семи блюд', price: 18000, total: 30, sold: 26 }],
      desc: [
        'Семь блюд по маршруту от Сианя до Самарканда: специи, тесто ручной работы и десерты, которые редко встретишь в меню.',
        'Шеф рассказывает историю каждого блюда. Есть вегетарианский вариант, сообщите о нём при покупке.',
      ],
    },
    {
      id: 'e6', cat: 'tech', day: 0, start: '18:00', end: '21:00',
      title: 'Frontend-митап: дизайн-системы в продакшене',
      venue: 'Коворкинг «Орбита»', address: 'ул. Сатпаева, 30а',
      organizer: 'Almaty Frontend',
      tiers: [{ id: 'a', name: 'Слушатель', price: 0, total: 150, sold: 139 }],
      desc: [
        'Три доклада о том, как команды поддерживают дизайн-систему, когда продукт растёт: токены, ревью компонентов и миграции.',
        'Пицца и нетворкинг после докладов. Запись выложим в канал сообщества.',
      ],
    },
    {
      id: 'e7', cat: 'music', day: 0, start: '23:00', end: '03:30', mine: true,
      title: 'Электронная ночь: Steppe Sound',
      venue: 'Клуб «Цех 12»', address: 'ул. Толе би, 286',
      organizer: ORG,
      tiers: [
        { id: 'a', name: 'Вход до полуночи', price: 4000, total: 150, sold: 150 },
        { id: 'b', name: 'Стандарт', price: 6000, total: 350, sold: 208 },
      ],
      desc: [
        'Четыре диджея из Алматы и Бишкека: глубокий хаус, этно-электроника и живая домбра в середине ночи.',
        'Вход строго 18+, на входе понадобится документ. Гардероб бесплатный.',
      ],
    },
    {
      id: 'e8', cat: 'art', day: 0, start: '13:00', end: '16:00',
      title: 'Мастер-класс по шелкографии',
      venue: 'Мастерская «Оттиск»', address: 'ул. Байтурсынова, 51',
      organizer: 'Мастерская «Оттиск»',
      tiers: [{ id: 'a', name: 'Участие с материалами', price: 9000, total: 12, sold: 9 }],
      desc: [
        'За три часа напечатаете собственный шоппер или футболку: от эскиза и трафарета до готового оттиска.',
        'Все материалы включены. Опыт не нужен, фартуки дадим.',
      ],
    },
    {
      id: 'e9', cat: 'music', day: 1, start: '19:00', end: '21:00',
      title: 'Вивальди при свечах: камерный оркестр',
      venue: 'Органный зал', address: 'ул. Желтоксан, 49',
      organizer: 'Филармоническое общество',
      tiers: [
        { id: 'a', name: 'Партер', price: 7000, total: 200, sold: 140 },
        { id: 'b', name: 'Первые ряды', price: 12000, total: 40, sold: 33 },
      ],
      desc: [
        '«Времена года» и малоизвестные концерты Вивальди в зале, освещённом тысячей свечей.',
        'Продолжительность два часа с антрактом. Детям до семи лет вход не рекомендуется.',
      ],
    },
    {
      id: 'e10', cat: 'talks', day: 1, start: '19:30', end: '21:00',
      title: 'Стендап-лекция о космосе: зачем нам Луна',
      venue: 'Сцена «Арба»', address: 'ул. Гоголя, 39',
      organizer: 'Научный клуб «Апогей»',
      tiers: [{ id: 'a', name: 'Входной билет', price: 4000, total: 120, sold: 58 }],
      desc: [
        'Астрофизик рассказывает о новой лунной гонке с шутками, но без упрощений: кто, зачем и когда снова высадится на Луну.',
        'Вопросы из зала приветствуются, лучшие получат научпоп-книги.',
      ],
    },
    {
      id: 'e11', cat: 'tech', day: 1, start: '10:00', end: '20:00', mine: true,
      title: 'Хакатон выходного дня: AI для города',
      venue: 'Коворкинг «Орбита»', address: 'ул. Сатпаева, 30а',
      organizer: ORG,
      tiers: [{ id: 'a', name: 'Участник', price: 0, total: 120, sold: 96 }],
      desc: [
        'Десять часов, команды до четырёх человек и реальные задачи от городских служб: транспорт, экология, доступная среда.',
        'Призовой фонд и менторы из продуктовых компаний. Еда и кофе весь день.',
      ],
    },
    {
      id: 'e12', cat: 'food', day: 1, start: '12:00', end: '22:00',
      title: 'Фестиваль уличной еды',
      venue: 'Парк «Арман»', address: 'ул. Розыбакиева, 75',
      organizer: 'Street Food Almaty',
      tiers: [{ id: 'a', name: 'Свободный вход', price: 0, total: 3000, sold: 1240 }],
      desc: [
        'Сорок фудтраков, локальные пекарни, кофе и лимонады. Детская зона и живая музыка с шести вечера.',
        'Вход свободный, регистрация нужна, чтобы получить карту фестиваля и купоны партнёров.',
      ],
    },
    {
      id: 'e13', cat: 'sport', day: 2, start: '11:00', end: '18:00',
      title: 'Турнир по стритболу 3×3',
      venue: 'Площадка «Кольцо»', address: 'мкр. Самал-2, 58',
      organizer: 'Лига дворового баскетбола',
      tiers: [
        { id: 'a', name: 'Зритель', price: 1000, total: 400, sold: 121 },
        { id: 'b', name: 'Команда из трёх игроков', price: 8000, total: 32, sold: 27 },
      ],
      desc: [
        'Тридцать две команды, сетка на выбывание и финал на закате. Диджей и судьи лиги весь день.',
        'Команды получают форму турнира, победители проходят в городской финал.',
      ],
    },
    {
      id: 'e14', cat: 'music', day: 2, start: '20:00', end: '23:00',
      title: 'Акустический вечер: песни у камина',
      venue: 'Арт-кафе «Пластинка»', address: 'ул. Тулебаева, 38',
      organizer: 'Арт-кафе «Пластинка»',
      tiers: [{ id: 'a', name: 'Входной билет', price: 3500, total: 60, sold: 22 }],
      desc: [
        'Три исполнителя, гитары и тихий зал. Авторские песни на казахском, русском и английском.',
        'Глинтвейн и чай включены в стоимость билета.',
      ],
    },
    {
      id: 'e15', cat: 'art', day: 3, start: '21:00', end: '23:30',
      title: 'Кино под открытым небом: советская фантастика',
      venue: 'Двор «Ботанический»', address: 'ул. Тимирязева, 36',
      organizer: 'Киноклуб «Плёнка»',
      tiers: [{ id: 'a', name: 'Место с пледом', price: 2500, total: 150, sold: 64 }],
      desc: [
        'Показываем классику советской фантастики на большом экране во дворе. Перед фильмом короткое вступление киноведа.',
        'Пледы и наушники выдаём на входе. При дожде показ переносится в зал.',
      ],
    },
    {
      id: 'e16', cat: 'talks', day: 4, start: '19:00', end: '21:00',
      title: 'Книжный клуб: обсуждаем современную прозу',
      venue: 'Книжный «Бумага»', address: 'ул. Кабанбай батыра, 85',
      organizer: 'Книжный «Бумага»',
      tiers: [{ id: 'a', name: 'Участник', price: 0, total: 25, sold: 19 }],
      desc: [
        'В этом месяце читаем роман молодого казахстанского автора и спорим о нём за чаем.',
        'Книгу можно купить в магазине со скидкой участника клуба.',
      ],
    },
    {
      id: 'e17', cat: 'tech', day: 5, start: '10:00', end: '18:00', mine: true,
      title: 'Product Camp: конференция продуктовых менеджеров',
      venue: 'Отель «Медеу», конференц-зал', address: 'ул. Горная, 506',
      organizer: ORG,
      tiers: [
        { id: 'a', name: 'Стандарт', price: 15000, total: 300, sold: 172 },
        { id: 'b', name: 'Бизнес с ужином', price: 35000, total: 60, sold: 21 },
      ],
      desc: [
        'Двенадцать докладов о росте продукта, исследованиях и работе с данными. Только практика компаний из Центральной Азии.',
        'В билет «Бизнес» входит ужин со спикерами и запись всех выступлений.',
      ],
    },
    {
      id: 'e18', cat: 'music', day: 6, start: '19:00', end: '22:30', mine: true,
      title: 'Домбра-рок: большой концерт',
      venue: 'Дворец спорта «Алатау»', address: 'пр. Абая, 44',
      organizer: ORG,
      tiers: [
        { id: 'a', name: 'Танцпол', price: 8000, total: 1500, sold: 1104 },
        { id: 'b', name: 'Трибуна', price: 12000, total: 800, sold: 412 },
        { id: 'c', name: 'VIP-ложа', price: 25000, total: 100, sold: 38 },
      ],
      desc: [
        'Пять групп, которые соединяют домбру и кобыз с тяжёлыми гитарами. Новая программа и световое шоу.',
        'Двери открываются в 18:00. Фуд-корт и мерч в фойе.',
      ],
    },
  ];

  /* ---------- dates ---------- */
  const dates = {
    today() { const d = new Date(); d.setHours(0, 0, 0, 0); return d; },
    addDays(d, n) { const x = new Date(d); x.setDate(x.getDate() + n); return x; },
    iso(d) {
      const p = (n) => String(n).padStart(2, '0');
      return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
    },
    parse(s) { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d); },
    offset(d) { return Math.round((d - dates.today()) / 864e5); },
    minutes(t) { const [h, m] = t.split(':').map(Number); return h * 60 + m; },
  };

  /* ---------- storage ---------- */
  function load(key, fallback) {
    try { const v = JSON.parse(localStorage.getItem(key)); return v ?? fallback; }
    catch (e) { return fallback; }
  }
  function save(key, value) { localStorage.setItem(key, JSON.stringify(value)); }

  function hydrate(raw) {
    const date = dates.parse(raw.date);
    const startMin = dates.minutes(raw.start);
    let endMin = dates.minutes(raw.end);
    if (endMin <= startMin) endMin += 1440; // ends after midnight
    const extra = Store.remote ? {} : load('ef_sold', {}); // the server already counts every sale
    const tiers = raw.tiers.map((t) => {
      const soldAll = t.sold + (extra[`${raw.id}:${t.id}`] || 0);
      return { ...t, soldAll, left: Math.max(0, t.total - soldAll) };
    });
    const photo = raw.photo || EVENT_PHOTOS[raw.id];
    return { ...raw, photo, date, dayOffset: dates.offset(date), startMin, endMin, tiers };
  }

  function makeCode() {
    const abc = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
    let s = '';
    for (let i = 0; i < 4; i++) s += abc[Math.floor(Math.random() * abc.length)];
    return `EF-${s}-${Math.floor(10 + Math.random() * 90)}`;
  }

  const Store = {
    events() {
      const today = dates.today();
      const base = BASE.map((e) => ({ ...e, date: dates.iso(dates.addDays(today, e.day)) }));
      return [...base, ...load('ef_events', [])]
        .map(hydrate)
        .sort((a, b) => a.date - b.date || a.startMin - b.startMin);
    },
    event(id) { return this.events().find((e) => e.id === id); },
    hydrate,

    addEvent(raw) {
      const list = load('ef_events', []);
      list.push(raw);
      save('ef_events', list);
    },

    tickets() { return load('ef_tickets', []); },

    /* Recently opened events, newest first. */
    recent() { return load('ef_recent', []); },
    addRecent(id) { save('ef_recent', [id, ...this.recent().filter((x) => x !== id)].slice(0, 8)); },
    clearRecent() { localStorage.removeItem('ef_recent'); },

    /* The unfinished "new event" form. */
    draft() { return load('ef_draft', null); },
    saveDraft(d) { save('ef_draft', d); },
    clearDraft() { localStorage.removeItem('ef_draft'); },

    favs() { return load('ef_favs', []); },
    isFav(id) { return this.favs().includes(id); },
    /* Returns the new state: true when the event is now saved. */
    toggleFav(id) {
      const list = this.favs();
      const i = list.indexOf(id);
      if (i === -1) list.push(id); else list.splice(i, 1);
      save('ef_favs', list);
      return i === -1;
    },

    /* items: [{ tier, n }] */
    buy(ev, items, holder) {
      const tickets = load('ef_tickets', []);
      const sold = load('ef_sold', {});
      let count = 0;
      items.forEach(({ tier, n }) => {
        for (let i = 0; i < n; i++) {
          tickets.push({
            id: `t${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`,
            code: makeCode(),
            eventId: ev.id,
            tierName: tier.name,
            price: tier.price,
            holder: holder.name,
            email: holder.email,
            createdAt: Date.now(),
          });
          count++;
        }
        const key = `${ev.id}:${tier.id}`;
        sold[key] = (sold[key] || 0) + n;
      });
      save('ef_tickets', tickets);
      save('ef_sold', sold);
      return count;
    },
  };

  /* Category photos, generated with GPT. A category without a file here keeps its geometric poster.
     Add one per line once the image is in img/, e.g.  music: 'img/music.jpg',  */
  const PHOTOS = {
    music: 'img/music.jpg',
    talks: 'img/talks.jpg',
    art: 'img/art.jpg',
    sport: 'img/sport.jpg',
    food: 'img/food.jpg',
    tech: 'img/tech.jpg',
  };

  /* Each demo event's own photo. Events without one (e.g. created by an organizer) use the category photo. */
  const EVENT_PHOTOS = {
    e1: PHOTOS.music, e2: PHOTOS.talks, e3: PHOTOS.art, e4: PHOTOS.sport, e5: PHOTOS.food, e6: PHOTOS.tech,
    ...Object.fromEntries(Array.from({ length: 12 }, (_, i) => [`e${i + 7}`, `img/ev-e${i + 7}.jpg`])),
  };

  window.EF = { CATS, ORG, PHOTOS, Store, dates };
})();
