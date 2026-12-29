/* Reception QR scanning (camera or photo) with the bundled jsQR library. Manual entry works without it. */
(() => {
  const root = document.querySelector('[data-scanner]');
  if (!root || typeof jsQR !== 'function') return;
  root.hidden = false;
  const q = (s) => root.querySelector(s);
  const video = q('[data-scan-video]'), start = q('[data-scan-start]'), stop = q('[data-scan-stop]');
  const message = q('[data-scan-message]');
  const canvas = document.createElement('canvas');
  const context = canvas.getContext('2d', { willReadFrequently: true });
  let stream = null;

  function read(source, width, height) {
    const scale = Math.min(1, 1600 / Math.max(width, height));
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    context.drawImage(source, 0, 0, canvas.width, canvas.height);
    const image = context.getImageData(0, 0, canvas.width, canvas.height);
    const code = jsQR(image.data, image.width, image.height);
    return code && code.data.trim();
  }

  // A scan only looks the booking up; staff still press "Check in" themselves.
  function found(text) {
    halt();
    const form = document.querySelector('[data-lookup]');
    form.querySelector('[data-ref]').value = text.slice(0, 80);
    form.requestSubmit();
  }

  function halt() {
    if (stream) stream.getTracks().forEach((t) => t.stop());
    stream = null;
    video.hidden = true; stop.hidden = true; start.disabled = false;
  }

  function tick() {
    if (!stream) return;
    const text = video.videoWidth && read(video, video.videoWidth, video.videoHeight);
    if (text) found(text); else setTimeout(tick, 200);
  }

  start.addEventListener('click', async () => {
    message.textContent = '';
    start.disabled = true;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      video.srcObject = stream;
      video.hidden = false; stop.hidden = false;
      await video.play();
      tick();
    } catch (_) {
      halt();
      message.textContent = root.dataset.lDenied;
    }
  });
  stop.addEventListener('click', halt);
  window.addEventListener('pagehide', halt);

  q('[data-scan-file]').addEventListener('change', (event) => {
    const file = event.target.files[0];
    if (!file) return;
    message.textContent = '';
    const image = new Image();
    image.onload = () => {
      const text = read(image, image.naturalWidth, image.naturalHeight);
      URL.revokeObjectURL(image.src);
      if (text) found(text); else message.textContent = root.dataset.lNone;
    };
    image.onerror = () => { message.textContent = root.dataset.lNone; };
    image.src = URL.createObjectURL(file);
    event.target.value = '';
  });
})();
