/* hero.js — تبديل الفيلم المميز: تلاشٍ متقاطع للخلفية، انتقال نص ناعم، وحالة الملصق النشط.
   كل البيانات من <script id="hero-data"> (مصدرها قاعدة البيانات). بدون JS يبقى الفيلم الأول ظاهراً وتعمل الروابط. */
(() => {
  const root = document.querySelector('[data-hero]');
  const dataEl = document.getElementById('hero-data');
  if (!root || !dataEl) return;

  const items = JSON.parse(dataEl.textContent);
  if (items.length < 2) return;
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const q = (sel) => root.querySelector(sel);

  const layers = [...root.querySelectorAll('[data-layer]')];
  const content = q('[data-hero-content]');
  const list = q('[data-selector-list]');
  const thumbs = [...root.querySelectorAll('.selector__item')];
  const counter = q('[data-selector-count]');
  const el = {
    title: q('[data-hero-title]'), genre: q('[data-hero-genre]'), duration: q('[data-hero-duration]'),
    age: q('[data-hero-age]'), desc: q('[data-hero-desc]'), badge: q('[data-hero-badge]'),
    next: q('[data-hero-next]'), when: q('[data-next-when]'), room: q('[data-next-room]'),
    price: q('[data-next-price]'), seats: q('[data-next-seats]'),
    book: q('[data-hero-book]'), details: q('[data-hero-details]'),
  };

  let index = 0, active = 0, token = 0;
  const pad = (n) => String(n).padStart(2, '0');
  const wrap = (i) => (i + items.length) % items.length;

  const setText = (node, value) => { node.textContent = value || ''; node.hidden = !value; };

  function fill(item) {
    el.title.textContent = item.title;
    el.title.classList.toggle('is-long', item.title.length > 28);
    el.genre.textContent = item.genre;
    el.duration.textContent = item.duration;
    setText(el.age, item.age);
    setText(el.desc, item.description);
    setText(el.badge, item.badge);
    if (item.next) {
      el.next.hidden = false;
      el.when.textContent = item.next.when;
      el.room.textContent = item.next.room;
      el.price.textContent = item.next.price;
      el.seats.textContent = document.documentElement.lang === "ar" ? `${item.next.seats} مقعداً متبقياً` : `${item.next.seats} seats left`;
    } else {
      el.next.hidden = true;
    }
    el.book.href = item.bookUrl;
    el.book.hidden = !item.bookable;
    el.details.href = item.detailsUrl;
  }

  function preload(i) {
    const item = items[wrap(i)];
    if (item && item.backdrop) { const img = new Image(); img.src = item.backdrop; }
  }

  // الخلفية: نحمّل الصورة في الطبقة الخلفية ثم نخفي القديمة بتلاشٍ (لا وميض فارغ)
  async function crossfade(item, myToken) {
    const next = layers[1 - active];
    const current = layers[active];
    const img = next.querySelector('img');
    next.style.setProperty('--zoom-d', item.zoomDesktop);
    next.style.setProperty('--zoom-m', item.zoomMobile);
    next.style.setProperty('--focus-d', item.focusDesktop);
    next.style.setProperty('--focus-m', item.focusMobile);
    if (item.backdrop) {
      next.removeAttribute('data-fallback');
      img.src = item.backdrop;
      try { await (img.decode ? img.decode() : Promise.resolve()); } catch (_) { /* الصورة ستظهر عند اكتمال التحميل */ }
    } else {
      next.setAttribute('data-fallback', item.palette);
      img.removeAttribute('src');
    }
    if (myToken !== token) return;          // طلب أحدث ألغى هذا
    next.classList.add('is-active');
    current.classList.remove('is-active');
    active = 1 - active;
  }

  function centerThumb(thumb) {
    if (!list || !thumb) return;
    // Relative scrolling from on-screen positions works in both directions (RTL scroll offsets are negative).
    const a = thumb.getBoundingClientRect(), b = list.getBoundingClientRect();
    list.scrollBy({ left: a.left + a.width / 2 - (b.left + b.width / 2), behavior: reduce ? 'auto' : 'smooth' });
  }

  function select(i, { focus = false } = {}) {
    i = wrap(i);
    if (i === index) return;
    index = i;
    const myToken = ++token;
    const item = items[i];

    thumbs.forEach((t, k) => {
      t.classList.toggle('is-active', k === i);
      if (k === i) t.setAttribute('aria-current', 'true'); else t.removeAttribute('aria-current');
    });
    if (counter) counter.textContent = `${pad(i + 1)} / ${pad(items.length)}`;
    centerThumb(thumbs[i]);
    preload(i + 1); preload(i - 1);
    crossfade(item, myToken);

    if (reduce) {
      fill(item);
    } else {
      content.classList.remove('is-entering');
      content.classList.add('is-leaving');
      setTimeout(() => {
        if (myToken !== token) return;
        fill(item);
        content.classList.remove('is-leaving');
        void content.offsetWidth;            // إعادة تشغيل حركة الدخول المتدرجة
        content.classList.add('is-entering');
      }, 170);
    }
    if (focus && thumbs[i]) thumbs[i].focus({ preventScroll: true });
  }

  thumbs.forEach((thumb, k) => {
    thumb.addEventListener('click', (e) => {
      if (k === index) return;               // الضغط على الملصق النشط يفتح صفحة الفيلم كالمعتاد
      e.preventDefault();
      select(k);
    });
    thumb.addEventListener('keydown', (e) => {
      const side = document.documentElement.dir === 'rtl' ? -1 : 1;
      const map = { ArrowRight: side, ArrowDown: 1, ArrowLeft: -side, ArrowUp: -1 };
      if (e.key in map) { e.preventDefault(); select(index + map[e.key], { focus: true }); }
      else if (e.key === 'Home') { e.preventDefault(); select(0, { focus: true }); }
      else if (e.key === 'End') { e.preventDefault(); select(items.length - 1, { focus: true }); }
    });
  });
  const prev = q('[data-selector-prev]'), next = q('[data-selector-next]');
  if (prev) prev.addEventListener('click', () => select(index - 1));
  if (next) next.addEventListener('click', () => select(index + 1));

  preload(1);
  centerThumb(thumbs[0]);

  // تبديل تلقائي كل 7 ثوانٍ، يتوقف أثناء التفاعل أو عند إخفاء الصفحة
  if (!reduce) {
    let timer, over = false;
    const restart = () => {
      clearInterval(timer);
      if (!over && !document.hidden && !root.contains(document.activeElement)) timer = setInterval(() => select(index + 1), 7000);
    };
    const bar = q('[data-selector]') || content;
    [content, bar].forEach((n) => {
      n.addEventListener('pointerenter', () => { over = true; restart(); });
      n.addEventListener('pointerleave', () => { over = false; restart(); });
    });
    root.addEventListener('focusin', restart);
    root.addEventListener('focusout', () => setTimeout(restart));
    document.addEventListener('visibilitychange', restart);
    root.addEventListener('click', restart);
    restart();
  }
})();
