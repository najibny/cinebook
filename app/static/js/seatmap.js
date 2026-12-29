/* seatmap.js — خريطة المقاعد التفاعلية (تكتب المقاعد المختارة في نموذج الحجز).
   - المقاعد المحجوزة معطّلة ولا يمكن اختيارها.
   - لوحة مفاتيح: الأسهم للتنقل، Enter/Space للاختيار.
   - الإجمالي هنا للعرض؛ الحساب الحقيقي في الخادم (booking_service). */
(() => {
  const toast = (message) => {
    const region = document.querySelector('[data-toast-region]');
    if (!region) return;
    const node = document.createElement('div');
    node.className = 'toast';
    node.textContent = message;
    region.appendChild(node);
    setTimeout(() => { node.classList.add('is-leaving'); setTimeout(() => node.remove(), 260); }, 2600);
  };

  const naturalKey = (label) => [label.charCodeAt(0), parseInt(label.slice(1), 10)];
  const sortSeats = (a, b) => { const [r1, n1] = naturalKey(a), [r2, n2] = naturalKey(b); return r1 - r2 || n1 - n2; };

  document.querySelectorAll('[data-seatmap]').forEach((root) => {
    const words = root.dataset;
    const unit = Number(root.dataset.unitPrice);
    const max = Number(root.dataset.max);
    const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: root.dataset.currency || 'USD' });
    const rows = [...root.querySelectorAll('.seatmap__row')].map((row) => [...row.querySelectorAll('.seat[data-seat]')]);
    const all = rows.flat();
    const chosen = new Set();
    const ui = {
      empty: root.querySelector('[data-summary-empty]'), list: root.querySelector('[data-summary-list]'),
      count: root.querySelector('[data-summary-count]'), total: root.querySelector('[data-summary-total]'),
    };

    // Phone: a compact total stays in reach until the full summary is on screen.
    const bar = root.querySelector('[data-seatbar]');
    const summary = root.querySelector('.seatmap__summary');
    let summaryVisible = false;
    const showBar = () => { bar.hidden = chosen.size === 0 || summaryVisible; };
    if (bar && 'IntersectionObserver' in window) {
      new IntersectionObserver(([entry]) => { summaryVisible = entry.isIntersecting; showBar(); }, { threshold: 0.35 }).observe(summary);
      root.querySelector('[data-bar-go]').addEventListener('click', () => summary.scrollIntoView({ behavior: 'smooth', block: 'center' }));
    }

    const snackRows = [...root.querySelectorAll('[data-snack]')];
    const quantity = (row) => row.querySelector('input[name="snack_qty"]');
    const format = (cents) => money.format(cents / 100);

    function setQuantity(row, value) {
      const input = quantity(row);
      input.value = String(Math.min(Number(input.dataset.max), Math.max(0, value || 0)));
    }
    snackRows.forEach((row) => row.querySelectorAll('[data-step]').forEach((button) => button.addEventListener('click', () => {
      setQuantity(row, Number(quantity(row).value) + Number(button.dataset.step));
      render();
    })));

    // Writes the snack lines into the summary and returns their total in cents.
    function renderSnacks() {
      const list = root.querySelector('[data-summary-snacks]');
      let total = 0;
      list.replaceChildren();
      snackRows.forEach((row) => {
        const count = Number(quantity(row).value);
        row.classList.toggle('is-chosen', count > 0);
        if (!count) return;
        const cents = count * Number(row.dataset.price);
        total += cents;
        const li = document.createElement('li');
        const label = document.createElement('span');
        label.textContent = `${row.querySelector('[data-snack-name]').textContent} × ${count}`;
        const price = document.createElement('bdi');
        price.dir = 'ltr';
        price.textContent = format(cents);
        li.append(label, price);
        list.appendChild(li);
      });
      root.querySelector('[data-snack-block]').hidden = total === 0;
      root.querySelector('[data-summary-snack-total]').textContent = format(total);
      return total;
    }

    function render() {
      const labels = [...chosen].sort(sortSeats);
      ui.list.innerHTML = '';
      labels.forEach((label) => { const li = document.createElement('li'); li.textContent = label; ui.list.appendChild(li); });
      ui.empty.hidden = labels.length > 0;
      ui.count.textContent = String(labels.length);
      root.querySelector('[data-summary-tickets]').textContent = format(labels.length * unit);
      ui.total.textContent = format(labels.length * unit + renderSnacks());
      if (bar) {
        root.querySelector('[data-bar-count]').textContent = String(labels.length);
        root.querySelector('[data-bar-total]').textContent = ui.total.textContent;
        showBar();
      }
      const holder = root.querySelector('[data-summary-inputs]');
      if (holder) {
        holder.replaceChildren(...labels.map((label) => Object.assign(document.createElement('input'), { type: 'hidden', name: 'seat', value: label })));
        root.querySelector('[data-confirm]').disabled = labels.length === 0;
      }
    }

    function toggle(seat) {
      const label = seat.dataset.seat;
      if (chosen.has(label)) {
        chosen.delete(label);
        seat.dataset.state = 'available';
        seat.setAttribute('aria-pressed', 'false');
        seat.setAttribute('aria-label', `${words.lSeat} ${label}, ${words.lAvailable}`);
      } else {
        if (chosen.size >= max) { toast(words.lMax); return; }
        chosen.add(label);
        seat.dataset.state = 'selected';
        seat.setAttribute('aria-pressed', 'true');
        seat.setAttribute('aria-label', `${words.lSeat} ${label}, ${words.lSelected}`);
      }
      render();
    }

    root.addEventListener('click', (e) => {
      const seat = e.target.closest('.seat[data-seat]');
      if (seat && !seat.disabled) toggle(seat);
    });

    // تنقل بالأسهم داخل الشبكة (يتخطى المقاعد المحجوزة)، مع tabindex متحرك لتفادي التنقل بـ Tab عبر 160 مقعداً
    const enabled = all.filter((s) => !s.disabled);
    enabled.forEach((s, i) => s.setAttribute('tabindex', i === 0 ? '0' : '-1'));
    root.addEventListener('focusin', (e) => {
      const seat = e.target.closest('.seat[data-seat]');
      if (!seat) return;
      enabled.forEach((s) => s.setAttribute('tabindex', s === seat ? '0' : '-1'));
    });
    root.addEventListener('keydown', (e) => {
      const seat = e.target.closest('.seat[data-seat]');
      if (!seat) return;
      const r = rows.findIndex((row) => row.includes(seat));
      const c = rows[r].indexOf(seat);
      const step = { ArrowRight: [0, 1], ArrowLeft: [0, -1], ArrowDown: [1, 0], ArrowUp: [-1, 0] }[e.key];
      if (!step) return;
      e.preventDefault();
      let rr = r + step[0], cc = c + step[1];
      while (rows[rr] && rows[rr][cc]) {
        if (!rows[rr][cc].disabled) { rows[rr][cc].focus(); return; }
        rr += step[0]; cc += step[1];
      }
    });
    (root.dataset.preselected || '').split(',').forEach((label) => {
      const seat = all.find((s) => s.dataset.seat === label && !s.disabled);
      if (seat) toggle(seat);
    });
    render();

    // Switching language reloads the page: keep the chosen seats and the typed name.
    const key = `seats:${location.pathname}`;
    const field = root.querySelector('input[name="customer_name"]');
    document.querySelectorAll('.lang-switch').forEach((link) => link.addEventListener('click', () => {
      try { sessionStorage.setItem(key, JSON.stringify({
        seats: [...chosen], name: field ? field.value : '',
        snacks: Object.fromEntries(snackRows.map((row) => [quantity(row).dataset.id, quantity(row).value])),
      })); } catch (_) { /* storage off */ }
    }));
    try {
      const saved = JSON.parse(sessionStorage.getItem(key));
      sessionStorage.removeItem(key);
      if (saved) {
        if (field && saved.name) field.value = saved.name;
        snackRows.forEach((row) => setQuantity(row, Number((saved.snacks || {})[quantity(row).dataset.id])));
        render();
        saved.seats.forEach((label) => {
          const seat = all.find((s) => s.dataset.seat === label && !s.disabled);
          if (seat && !chosen.has(label)) toggle(seat);
        });
      }
    } catch (_) { /* nothing saved */ }

    const form = root.closest('form');
    const nameInput = root.querySelector('input[name="customer_name"]');
    if (nameInput) {
      nameInput.addEventListener('invalid', () => nameInput.setCustomValidity(nameInput.dataset.requiredMessage));
      nameInput.addEventListener('input', () => nameInput.setCustomValidity(''));
    }
    if (form) {
      form.addEventListener('submit', () => { root.querySelector('[data-confirm]').disabled = true; });
      window.addEventListener('pageshow', () => render());  // back button: re-enable
    }
  });

  // عناصر عامة في صفحة المعاينة: إرسال النموذج عند تغيير العرض، وفتح الحوار
  document.querySelectorAll('[data-autosubmit]').forEach((s) => s.addEventListener('change', () => s.form.submit()));
  document.querySelectorAll('[data-dialog-open]').forEach((b) => b.addEventListener('click', () => {
    const dialog = document.getElementById(b.dataset.dialogOpen);
    if (dialog && dialog.showModal) dialog.showModal();
  }));
})();
