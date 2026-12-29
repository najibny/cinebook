/* Draws the saved booking on a canvas and downloads it as a PNG.
   Everything comes from the server (#ticket-data); the QR modules are the real ones for this reference. */
(() => {
  const button = document.querySelector('[data-download]');
  const print = document.querySelector('[data-print]');
  if (print) { print.hidden = false; print.onclick = () => window.print(); }
  if (!button) return;
  const data = JSON.parse(document.getElementById('ticket-data').textContent);
  const status = document.querySelector('[data-download-status]');
  const preview = document.querySelector('[data-download-preview]');
  const W = 1080, PAD = 60;
  const DISPLAY = '"Oswald Variable", Cairo, sans-serif', BODY = '"Inter Variable", Cairo, sans-serif';
  const COLORS = { bg: '#0b1220', card: '#142033', band: '#8f2942', text: '#f2f4f8', muted: '#a7b2c5', line: '#3a4a68' };

  const isArabic = (text) => /[\u0600-\u06FF]/.test(text);

  // Word wrap; a single word wider than the line is split so nothing is ever clipped.
  function wrap(ctx, text, width) {
    const lines = [];
    let line = '';
    for (const word of String(text).split(/\s+/).filter(Boolean)) {
      const next = line ? `${line} ${word}` : word;
      if (ctx.measureText(next).width <= width) { line = next; continue; }
      if (line) lines.push(line);
      line = '';
      for (const char of word) {
        if (ctx.measureText(line + char).width > width) { lines.push(line); line = ''; }
        line += char;
      }
    }
    if (line) lines.push(line);
    return lines;
  }

  // x is measured from the reading side (left in English, right in Arabic).
  function write(ctx, text, x, y, width, size, { color = COLORS.text, weight = 600, family = BODY } = {}) {
    ctx.font = `${weight} ${size}px ${family}`;
    ctx.fillStyle = color;
    ctx.textAlign = data.rtl ? 'right' : 'left';
    ctx.direction = isArabic(String(text)) ? 'rtl' : 'ltr';
    const lineHeight = Math.round(size * 1.35);
    const lines = wrap(ctx, text, width);
    lines.forEach((line, i) => ctx.fillText(line, data.rtl ? W - x : x, y + size + i * lineHeight));
    return y + lines.length * lineHeight;
  }

  const left = (x, width) => (data.rtl ? W - x - width : x);

  function draw(ctx, poster) {
    ctx.fillStyle = COLORS.card;
    ctx.fillRect(0, 0, W, ctx.canvas.height);
    ctx.fillStyle = data.state === 'cancelled' ? '#3a4152' : COLORS.band;
    ctx.fillRect(0, 0, W, 150);
    write(ctx, 'CINEBOOK STUDIO', PAD, 48, 640, 44, { family: DISPLAY, weight: 700 });
    ctx.font = `700 30px ${BODY}`;
    const pill = ctx.measureText(data.status).width + 56;
    const pillX = data.rtl ? PAD : W - PAD - pill;
    ctx.strokeStyle = COLORS.text; ctx.lineWidth = 3;
    ctx.strokeRect(pillX, 46, pill, 60);
    ctx.textAlign = 'center'; ctx.direction = data.rtl ? 'rtl' : 'ltr'; ctx.fillStyle = COLORS.text;
    ctx.fillText(data.status, pillX + pill / 2, 87);

    // poster and title
    const top = 190, pw = 260, ph = 390, px = left(PAD, pw);
    if (poster) {
      const scale = Math.max(pw / poster.naturalWidth, ph / poster.naturalHeight);
      const sw = pw / scale, sh = ph / scale;
      ctx.drawImage(poster, (poster.naturalWidth - sw) / 2, (poster.naturalHeight - sh) / 2, sw, sh, px, top, pw, ph);
    } else {
      ctx.fillStyle = COLORS.bg; ctx.fillRect(px, top, pw, ph);
      ctx.strokeStyle = COLORS.line; ctx.strokeRect(px, top, pw, ph);
      ctx.textAlign = 'center'; ctx.fillStyle = COLORS.muted; ctx.font = `500 26px ${BODY}`;
      ctx.fillText(data.noPoster, px + pw / 2, top + ph / 2);
    }
    const beside = PAD + pw + 40;
    const titleEnd = write(ctx, data.title, beside, top, W - beside - PAD, 52, { family: DISPLAY, weight: 700 });

    // customer name beside the poster, the other label/value pairs in two columns below
    const [[nameLabel, name], ...pairs] = data.fields;
    let y = write(ctx, nameLabel, beside, titleEnd + 20, W - beside - PAD, 26, { color: COLORS.muted, weight: 500 });
    y = write(ctx, name, beside, y - 4, W - beside - PAD, 36, { weight: 700 });
    y = Math.max(y, top + ph) + 28;
    const column = (W - PAD * 2 - 40) / 2;
    for (let i = 0; i < pairs.length; i += 2) {
      let bottom = y;
      pairs.slice(i, i + 2).forEach(([label, value], n) => {
        const x = PAD + n * (column + 40);
        const end = write(ctx, label, x, y, column, 26, { color: COLORS.muted, weight: 500 });
        bottom = Math.max(bottom, write(ctx, value, x, end - 4, column, 36, { weight: 700 }));
      });
      y = bottom + 16;
    }
    // snack lines and the final total: name on the reading side, amount on the other
    const amountWidth = 240;
    const row = (label, amount, size, color) => {
      const end = write(ctx, label, PAD, y, W - PAD * 2 - amountWidth - 20, size, { color, weight: 700 });
      ctx.font = `700 ${size}px ${BODY}`; ctx.fillStyle = color; ctx.direction = 'ltr';
      ctx.textAlign = data.rtl ? 'left' : 'right';
      ctx.fillText(amount, data.rtl ? PAD : W - PAD, y + size);
      y = end + 6;
    };
    if (data.snacks.length) {
      y = write(ctx, data.snacksLabel, PAD, y, W - PAD * 2, 26, { color: COLORS.muted, weight: 500 }) + 4;
      data.snacks.forEach(([label, amount]) => row(label, amount, 30, COLORS.text));
      y += 8;
    }
    row(data.total[0], data.total[1], 40, COLORS.text);
    y += 10;

    ctx.strokeStyle = COLORS.line; ctx.setLineDash([18, 14]);
    ctx.beginPath(); ctx.moveTo(PAD, y); ctx.lineTo(W - PAD, y); ctx.stroke(); ctx.setLineDash([]);
    y += 40;

    if (data.qr.length) {
      const cell = 18, size = (data.qr.length + 8) * cell, qx = (W - size) / 2;  // 4-module white margin
      ctx.fillStyle = '#fff'; ctx.fillRect(qx, y, size, size);
      ctx.fillStyle = '#000';
      data.qr.forEach((row, r) => [...row].forEach((dot, c) => {
        if (dot === '1') ctx.fillRect(qx + (c + 4) * cell, y + (r + 4) * cell, cell, cell);
      }));
      y += size + 24;
    }

    const center = (text, size, color, family = BODY, weight = 600) => {
      ctx.font = `${weight} ${size}px ${family}`; ctx.fillStyle = color; ctx.textAlign = 'center';
      ctx.direction = isArabic(text) ? 'rtl' : 'ltr';
      wrap(ctx, text, W - PAD * 2).forEach((line) => { ctx.fillText(line, W / 2, y + size); y += size * 1.45; });
    };
    center(data.refLabel, 28, COLORS.muted);
    center(data.reference, 76, COLORS.text, DISPLAY, 700);
    center(data.note, 30, data.state === 'cancelled' ? '#f0b4c2' : COLORS.muted);
    return Math.ceil(y + 40);
  }

  const loadImage = (url) => new Promise((resolve) => {
    if (!url) { resolve(null); return; }
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => resolve(null);  // missing artwork: placeholder
    image.src = url;
  });

  async function build() {
    const sample = `${data.title} ${data.note} ${data.fields.flat().join(' ')} ${data.snacks.flat().join(' ')} ${data.total.join(' ')} CB0123456789`;
    await Promise.all(['500', '700'].flatMap((w) => ['"Oswald Variable"', '"Inter Variable"', 'Cairo']
      .map((f) => document.fonts.load(`${w} 40px ${f}`, sample).catch(() => {}))));
    const poster = await loadImage(data.poster);
    const canvas = document.createElement('canvas');
    canvas.width = W; canvas.height = 2600;
    const height = draw(canvas.getContext('2d'), poster);  // first pass measures
    canvas.height = height;
    draw(canvas.getContext('2d'), poster);
    return new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('empty'))), 'image/png'));
  }

  button.hidden = false;
  button.addEventListener('click', async () => {
    button.disabled = true;
    try {
      const url = URL.createObjectURL(await build());
      const link = Object.assign(document.createElement('a'), { href: url, download: `CineBook-Ticket-${data.reference}.png` });
      document.body.appendChild(link); link.click(); link.remove();
      preview.src = url; preview.hidden = false;
      status.textContent = status.dataset.lDone;
    } catch (_) {
      status.textContent = status.dataset.lFail;
    }
    button.disabled = false;
  });
})();
