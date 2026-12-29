/* motion.js — كشف الأقسام عند التمرير (IntersectionObserver). لا يتدخل في التمرير الطبيعي.
   المحتوى ظاهر دائماً بدون JS (الإخفاء الأولي مشروط بوجود الصنف html.js في CSS). */
(() => {
  const items = [...document.querySelectorAll('[data-reveal]')];
  if (!items.length) return;
  const show = (el) => el.classList.add('is-visible');
  if (!('IntersectionObserver' in window) || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    items.forEach(show);
    return;
  }

  // تأخير متدرج بين العناصر المتجاورة
  const groups = new Map();
  items.forEach((el) => {
    const parent = el.parentElement;
    const index = groups.get(parent) || 0;
    groups.set(parent, index + 1);
    el.style.setProperty('--reveal-delay', `${Math.min(index, 7) * 60}ms`);
  });

  const io = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      const rail = entry.target.matches('[data-rail]') ? entry.target : null;
      if (rail) rail.querySelectorAll('[data-reveal]').forEach(show);
      else show(entry.target);
      io.unobserve(entry.target);
    });
  }, { rootMargin: '0px 0px -6% 0px', threshold: 0.05 });

  // القوائم الأفقية: نراقب الحاوية لا كل بطاقة (البطاقات الجانبية المخفية جزئياً يجب أن تظهر فوراً)
  const observed = new Set();
  items.forEach((el) => {
    const rail = el.closest('[data-rail]');
    const target = rail || el;
    if (!observed.has(target)) { observed.add(target); io.observe(target); }
  });
})();

/* Count dashboard figures up once; the server's text is always restored exactly. */
if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
  document.querySelectorAll('.kpis strong, .kpis b').forEach((node) => {
    const final = node.textContent, m = final.match(/^(\D*)([\d,]+(?:\.\d+)?)(\D*)$/);
    if (!m) return;
    const target = Number(m[2].replace(/,/g, '')), digits = (m[2].split('.')[1] || '').length;
    let start;
    const step = (now) => {
      start = start || now;
      const p = Math.min((now - start) / 700, 1);
      node.textContent = p === 1 ? final : m[1] + (target * (1 - (1 - p) ** 3)).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits }) + m[3];
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
}
