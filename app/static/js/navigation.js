/* navigation.js — الرأس الشفاف، قائمة الموظفين، وقائمة مساحات العمل المنزلقة (كلها تعمل كتحسين فوق HTML صالح بدون JS) */
(() => {
  const header = document.querySelector('[data-site-header]');
  if (header) {
    const update = () => header.classList.toggle('is-scrolled', window.scrollY > 24);
    update();
    window.addEventListener('scroll', update, { passive: true });
  }

  document.querySelectorAll('[data-staff-menu]').forEach((menu) => {
    document.addEventListener('click', (e) => { if (menu.open && !menu.contains(e.target)) menu.open = false; });
    menu.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && menu.open) { menu.open = false; menu.querySelector('summary').focus(); }
    });
  });

  // قائمة مساحات العمل على الشاشات الصغيرة
  const sidebar = document.querySelector('[data-sidebar]');
  if (sidebar) {
    const scrim = document.querySelector('.sidebar-scrim');
    const setOpen = (open) => {
      sidebar.classList.toggle('is-open', open);
      if (scrim) scrim.hidden = !open;
      document.body.style.overflow = open ? 'hidden' : '';
    };
    document.querySelectorAll('[data-sidebar-open]').forEach((b) => b.addEventListener('click', () => setOpen(true)));
    document.querySelectorAll('[data-sidebar-close]').forEach((b) => b.addEventListener('click', () => setOpen(false)));
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') setOpen(false); });
  }
})();
