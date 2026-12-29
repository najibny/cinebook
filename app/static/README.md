# Static assets organization (تنظيم الملفات الثابتة)

All artwork is stored **locally** — the application never depends on an external image service.

```
app/static/
├── images/
│   ├── posters/       # final vertical movie posters  (e.g. midnight-meridian.jpg, 2:3 ratio)
│   ├── backdrops/     # final wide backdrops           (e.g. midnight-meridian.jpg, 16:9 ratio)
│   └── placeholders/  # generated fallback artwork ONLY (never final art)
├── css/   (Phase 3)
├── js/    (Phase 3)
└── icons/ (Phase 3 — SVG)
```

## How it works
- `Movie.poster_path` / `Movie.backdrop_path` store a **relative path inside `images/`**, e.g. `posters/midnight-meridian.jpg`.
- The API exposes `poster_url` / `backdrop_url`. The URL is returned **only if the file really exists**;
  otherwise it is `null` and the interface (Phase 3) shows fallback artwork from `placeholders/`.
- Demo movies already reference the conventional names, but **no image files are shipped in Phase 2**.
  Adding a file with the matching name is enough for it to appear — no code or database change needed.

## Usage rights
Only add posters/backdrops you are allowed to use (your own work, licensed, public-domain, or
Creative-Commons with proper attribution). Keep a short credit list in `docs/` for every final asset.
